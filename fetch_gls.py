"""Fetch pallet move history from GLS (Goods Location System) Move Management.

Endpoint (per-DC, internal Walmart network only):
    POST http://nimservices.s{DC}.us.wal-mart.com:7099/glsmm/us/{DC}/moves/search
         ?includelinks=true&partialLinks=true

Request body (key fields):
    containerTagIds : list of 10-digit container tag IDs  (≤10 per call)
    moveStartDate   : ISO-8601 UTC e.g. "2026-04-01T04:00:00.000Z"
    moveEndDate     : ISO-8601 UTC e.g. "2026-04-21T23:59:59.999Z"

Auth headers (from WMT session — captured by browser extension or manual paste):
    wmt-token, wmt-userid, wmt-businessunitid, wmt-security-id, wmt-req-source
Cookie:
    JSESSIONID (from the GLS site's cookies)
"""
from __future__ import annotations

import logging
import uuid
from datetime import datetime, timezone
from typing import Any

import httpx

logger = logging.getLogger(__name__)

_MAX_IDS_PER_BATCH = 10      # GLS UI enforces ≤10 container IDs per search


# ── URL / header helpers ────────────────────────────────────────────────────

def _dc_str(dc_number: int | str) -> str:
    """Zero-pad DC number to 5 digits: 6070 → '06070'."""
    return str(int(dc_number)).zfill(5)


def _search_url(dc: str) -> str:
    corr = str(uuid.uuid4())
    now  = datetime.now()
    ts   = now.strftime("%m-%d %H:%M:%S.") + f"{now.microsecond // 1000:03d}"
    return (
        f"http://nimservices.s{dc}.us.wal-mart.com:7099"
        f"/glsmm/us/{dc}/moves/search"
        f"?includelinks=true&partialLinks=true"
        f"&wmt-correlationid={corr}&wmt-reqorigints={ts}"
    )


def _headers(
    token: str,
    userid: str,
    jsessionid: str,
    dc: str,
    businessunitid: str,
    security_id: str,
) -> dict:
    base = f"http://nimservices.s{dc}.us.wal-mart.com:7099"
    return {
        "accept":             "*/*",
        "accept-encoding":    "gzip, deflate",
        "accept-language":    "en-US,en",
        "connection":         "keep-alive",
        "content-type":       "application/json",
        "host":               f"nimservices.s{dc}.us.wal-mart.com:7099",
        "origin":             base,
        "referer":            f"{base}/UI/mm/us/{dc}/",
        "wmt-businessunitid": businessunitid,
        "wmt-req-source":     "1",
        "wmt-security-id":    security_id,
        "wmt-token":          token,
        "wmt-userid":         userid,
        # Only send JSESSIONID cookie if we actually have one — sending an
        # empty value corrupts the Cookie header and may cause GLS to reject
        # the request even though WMT-Token alone is often sufficient.
        **({"cookie": f"JSESSIONID={jsessionid}"} if jsessionid else {}),
    }


def _to_iso(date_str: str, end_of_day: bool = False) -> str:
    """Convert 'YYYY-MM-DD' to a GLS-compatible ISO-8601 UTC timestamp."""
    dt = datetime.strptime(date_str, "%Y-%m-%d").replace(tzinfo=timezone.utc)
    if end_of_day:
        return dt.strftime("%Y-%m-%dT23:59:59.999Z")
    return dt.strftime("%Y-%m-%dT04:00:00.000Z")     # 4 AM UTC ≈ midnight CST


# ── Core search ─────────────────────────────────────────────────────────────

def _batch_search(
    client: httpx.Client,
    hdrs: dict,
    dc: str,
    container_ids: list[str],
    start_date: str,    # YYYY-MM-DD
    end_date: str,      # YYYY-MM-DD
) -> list[dict]:
    """POST a single batch (≤10 IDs) and return the raw moves list."""
    url     = _search_url(dc)
    payload = {
        "containerTagIds": container_ids,
        "moveStartDate":   _to_iso(start_date, end_of_day=False),
        "moveEndDate":     _to_iso(end_date,   end_of_day=True),
        "moveTypes":       [],
        "statuses":        [],
        "subcenters":      [],   # empty = all
        "toModules":       [],
        "whseAreas":       [],   # empty = all
    }
    resp = client.post(url, json=payload, headers=hdrs, timeout=20)

    if resp.status_code == 401:
        raise PermissionError(
            "GLS WMT-Token expired or invalid (HTTP 401). "
            "Paste fresh credentials from the GLS Network tab."
        )
    if resp.status_code == 403:
        raise PermissionError(
            "GLS session rejected (HTTP 403). "
            "Paste a fresh JSESSIONID from the GLS Cookies tab."
        )
    if resp.status_code == 204:
        return []   # 204 No Content = valid "no moves found" response from GLS
    if resp.status_code not in (200, 201):
        raise ConnectionError(
            f"GLS API returned HTTP {resp.status_code}: {resp.text[:300]}"
        )

    data = resp.json()
    # Gracefully handle list or dict response shapes
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        for key in ("moves", "data", "content", "results"):
            if isinstance(data.get(key), list):
                return data[key]
    return []


def fetch_move_history(
    token: str,
    userid: str,
    jsessionid: str,
    businessunitid: str,
    security_id: str,
    container_ids: list[str],
    start_date: str,
    end_date: str,
    dc_number: int | str = 6070,
) -> list[dict[str, Any]]:
    """Fetch GLS move history for any number of container IDs.

    Batches into groups of ≤10 (GLS server limit) and merges results.

    Args:
        token          : wmt-token header value.
        userid         : wmt-userid (e.g. 'gsarina').
        jsessionid     : JSESSIONID cookie value from the GLS site.
        businessunitid : wmt-businessunitid (e.g. '7805').
        security_id    : wmt-security-id (e.g. '11307').
        container_ids  : 10-digit container tag IDs (last 10 digits of extract_id from GDP's receivingJson).
        start_date     : 'YYYY-MM-DD' window start.
        end_date       : 'YYYY-MM-DD' window end.
        dc_number      : Distribution center number (default 6070).

    Returns:
        Flat list of raw move dicts from the GLS API.
        Pass each through :func:`normalize_move` for display.

    Raises:
        PermissionError : 401/403 — credentials expired.
        ConnectionError : non-200 response or network failure.
    """
    if not container_ids:
        return []

    unique_ids = list(dict.fromkeys(
        cid.strip() for cid in container_ids if cid and cid.strip()
    ))
    if not unique_ids:
        return []

    dc   = _dc_str(dc_number)
    hdrs = _headers(token, userid, jsessionid, dc, businessunitid, security_id)
    all_moves: list[dict] = []

    with httpx.Client(verify=False, timeout=30) as client:
        for i in range(0, len(unique_ids), _MAX_IDS_PER_BATCH):
            batch = unique_ids[i : i + _MAX_IDS_PER_BATCH]
            logger.info(
                "GLS search batch %d: %d IDs → DC=%s  %s→%s",
                i // _MAX_IDS_PER_BATCH + 1, len(batch), dc, start_date, end_date,
            )
            moves = _batch_search(client, hdrs, dc, batch, start_date, end_date)
            all_moves.extend(moves)
            logger.info("  → %d moves", len(moves))

    return all_moves


# ── Normalizer ───────────────────────────────────────────────────────────────

def normalize_move(move: dict, *, _debug_logged: list | None = None) -> dict:
    """Flatten a raw GLS move object into a display-friendly dict.

    The GLS API returns a mix of nested user objects and epoch-ms timestamps,
    so we deal with both here rather than in the template.
    """
    if _debug_logged is not None and not _debug_logged:
        _debug_logged.append(True)
        import json, pathlib, tempfile
        _dump = pathlib.Path(tempfile.gettempdir()) / "gls_raw_move.json"
        _dump.write_text(json.dumps(move, default=str, indent=2))
        logger.info("[GLS normalize] raw move dumped to %s", _dump)

    # ── Helpers ──────────────────────────────────────────────────────────────
    def g(*keys: str, default: Any = None) -> Any:
        """First non-None, non-empty-string value across candidate keys."""
        for k in keys:
            v = move.get(k)
            if v is not None and v != "":
                return v
        return default

    def user_id_from(field: str) -> str | None:
        """Pull userID out of a nested GLS user object."""
        obj = move.get(field)
        if not isinstance(obj, dict):
            return None
        uid = obj.get("userID") or obj.get("userId") or obj.get("userName")
        return str(uid).strip() if uid else None

    def loc_str_from(*fields: str) -> str | None:
        """Extract a location string from GLS fields that may be str or dict.

        GLS returns location objects like {whLocNbr: 'L7865', ...} in some
        fields and plain strings in others. We handle both.
        """
        for field in fields:
            v = move.get(field)
            if v is None or v == "":
                continue
            if isinstance(v, str):
                return v
            if isinstance(v, (int, float)):
                return str(v)
            if isinstance(v, dict):
                # Try common WMS location key names in priority order
                for key in ("whLocNbr", "locationId", "locNbr", "modNbr",
                             "moduleNumber", "name", "id", "location"):
                    val = v.get(key)
                    if val is not None and val != "":
                        return str(val)
                # Last resort: first non-empty string value in the dict
                for val in v.values():
                    if isinstance(val, str) and val.strip():
                        return val.strip()
        return None

    def epoch_ms_to_str(v: Any) -> str | None:
        """Convert epoch milliseconds int → 'YYYY-MM-DD HH:MM' UTC."""
        if v is None:
            return None
        try:
            dt = datetime.fromtimestamp(int(v) / 1000, tz=timezone.utc)
            return dt.strftime("%Y-%m-%d %H:%M")
        except (ValueError, OSError, OverflowError):
            return str(v)

    def date_field(*keys: str) -> str | None:
        """Try keys; convert epoch-ms ints, pass ISO strings through."""
        for k in keys:
            v = move.get(k)
            if v is None or v == "":
                continue
            return epoch_ms_to_str(v) if isinstance(v, (int, float)) else str(v)
        return None

    def infer_status() -> str | None:
        """Try explicit status fields first; fall back to completedOn presence."""
        v = g("status", "statusDescription", "moveStatus", "moveStatusCode")
        if v:
            return str(v)
        if move.get("completedOn"):
            return "Completed"
        return None

    # ── Mapping ───────────────────────────────────────────────────────────────
    return {
        "move_id":       g("id", "moveId", "moveID"),
        "creation_date": date_field("createDate", "creationDate", "createTs"),
        # GLS timestamp lifecycle: created → worker picks it up (startedOn) → finished (completedOn)
        "started_on":    date_field("startedOn",   "startDate",     "startTs"),
        "completed_on":  date_field("completedOn", "completedDate", "completedTs"),
        "container_id":  g("containerTag", "containerId", "containerTagId"),
        "priority":      g("priority", "movePriority"),
        # assignedTo = operator who will execute; assignedBy = supervisor who created it
        "user_id":       user_id_from("assignedTo") or user_id_from("assignedBy"),
        "move_type":     g("typeDescription", "moveType", "moveTypeCode", "type"),
        "status":        infer_status(),
        "from_location": loc_str_from("fromWhLoc", "fromLocation", "fromLoc", "fromModule"),
        "to_location":   loc_str_from("toWhLoc",   "toLocation",  "toLoc",  "destLocation"),
        "whse_area":     g("whseArea", "warehouseArea", "area"),
        "sub_center":    g("subCenter", "subcenter", "subCenterId"),
        "batch_number":  g("batchNumber", "batch", "batchId"),
        "reporting_loc": g("reportingLocation", "reportingLoc"),
    }
