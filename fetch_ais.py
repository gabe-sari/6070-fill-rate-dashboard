"""Fetch YMS Gate Summary (trailer IDs) from the AIS Looker instance.

Auth — how it works
--------------------
Looker uses a **double-submit CSRF pattern**.  Two cookies are required:

* ``rack.session``  — authenticates the user (HttpOnly, browser JS can't read it)
* ``XSRF-TOKEN``    — CSRF guard; must appear in both the Cookie header AND
                        the ``X-CSRF-Token`` request header

The browser extension reads **both** from ``lookersc.walmart.com`` via the
privileged ``chrome.cookies`` API and POSTs them to the dashboard backend.
This module receives a pre-built cookie string and fires the Looker REST API.

Returns
-------
fetch_trailer_map() → dict[str, str]   {delivery_id_str: trailer_id_str}
"""
import warnings
from datetime import datetime, timedelta

import httpx

warnings.filterwarnings("ignore")

LOOKER_BASE = "https://lookersc.walmart.com"
AIS_MODEL   = "ais_bq_model"
AIS_VIEW    = "yms_gate_summary"

# Pad the date window so trailers that arrived before the review week are caught
_PAD_DAYS = 3


# ── Cookie / CSRF helpers ─────────────────────────────────────────────────────

def _extract_xsrf(cookie_str: str) -> str:
    """Pull XSRF-TOKEN or CSRF-TOKEN out of a raw Cookie header string.

    Works on both the full header value a browser would send, e.g.:
        rack.session=abc; XSRF-TOKEN=xyz; other=val
    and on a plain rack.session-only string (returns "").
    """
    for segment in cookie_str.split(";"):
        segment = segment.strip()
        for name in ("XSRF-TOKEN", "CSRF-TOKEN", "xsrf-token", "csrf-token"):
            if segment.startswith(name + "="):
                return segment.split("=", 1)[1].strip()
    return ""


def _build_headers(cookie_str: str) -> dict:
    """Build request headers from the raw cookie string.

    Automatically includes X-CSRF-Token when XSRF-TOKEN is present.
    """
    xsrf = _extract_xsrf(cookie_str)
    h = {
        "accept":           "application/json, text/javascript, */*; q=0.01",
        "accept-language":  "en-US,en;q=0.9",
        "content-type":     "application/json",
        "origin":           LOOKER_BASE,
        "referer":          f"{LOOKER_BASE}/",
        "cookie":           cookie_str,
        "x-requested-with": "XMLHttpRequest",
    }
    if xsrf:
        h["x-csrf-token"] = xsrf
    return h


def _normalise_delivery_id(raw) -> str | None:
    """'38843501.0' or 38843501.0 → '38843501'.  Returns None on failure."""
    s = str(raw).strip()
    if not s or s.lower() in ("nan", "none", ""):
        return None
    try:
        val = int(float(s))
        return str(val) if val != 0 else None
    except (ValueError, TypeError):
        return s or None


# ── Public API ────────────────────────────────────────────────────────────────

def verify_session(cookie_str: str) -> dict:
    """Quick health-check against /api/4.0/session.

    Returns::
        {"ok": True,  "xsrf_found": True/False}
     or
        {"ok": False, "error": "human-readable message"}
    """
    with httpx.Client(verify=False, timeout=20) as client:
        try:
            resp = client.get(
                f"{LOOKER_BASE}/api/4.0/session",
                headers=_build_headers(cookie_str),
            )
        except httpx.ConnectError as exc:
            return {"ok": False, "error": f"Cannot reach lookersc.walmart.com: {exc}"}

        if resp.status_code == 401:
            return {
                "ok": False,
                "error": (
                    "Looker session expired (HTTP 401). "
                    "Paste a fresh Cookie header from the Network tab."
                ),
            }
        if resp.status_code not in (200, 204):
            return {
                "ok": False,
                "error": f"Looker returned HTTP {resp.status_code}",
            }

        xsrf_found = bool(_extract_xsrf(cookie_str))
        return {"ok": True, "xsrf_found": xsrf_found}


def fetch_trailer_map(
    cookie_str: str,
    dc_number: int | str,
    start_date: str,   # YYYY-MM-DD
    end_date: str,     # YYYY-MM-DD
) -> dict[str, str]:
    """Query AIS / Looker and return ``{delivery_id: trailer_id}``.

    The date range is padded by ``_PAD_DAYS`` days on each side.

    Raises:
        PermissionError  – 401 (expired) or 403 (CSRF / access denied)
        ConnectionError  – network failure or unexpected HTTP status
        ValueError       – unexpected API response shape
    """
    try:
        start_dt = datetime.strptime(start_date, "%Y-%m-%d") - timedelta(days=_PAD_DAYS)
        end_dt   = datetime.strptime(end_date,   "%Y-%m-%d") + timedelta(days=_PAD_DAYS)
    except ValueError:
        start_dt = datetime.today() - timedelta(days=7 + _PAD_DAYS)
        end_dt   = datetime.today() + timedelta(days=_PAD_DAYS)

    # Looker date filter: "YYYY/MM/DD to YYYY/MM/DD"
    date_filter = (
        f"{start_dt.strftime('%Y/%m/%d')} to {end_dt.strftime('%Y/%m/%d')}"
    )

    query_body = {
        "model": AIS_MODEL,
        "view":  AIS_VIEW,
        "fields": [
            f"{AIS_VIEW}.delivery_number",
            f"{AIS_VIEW}.trailer_id",
            f"{AIS_VIEW}.carrier_id",
            f"{AIS_VIEW}.delivery_type_code",
            f"{AIS_VIEW}.arrival_time_time",
        ],
        "filters": {
            f"{AIS_VIEW}.dc_number":            str(dc_number),
            f"{AIS_VIEW}.arrival_or_departure": "Arrival",
            f"{AIS_VIEW}.date_time":            date_filter,
        },
        "sorts":  [f"{AIS_VIEW}.arrival_time_time desc"],
        "limit":  "5000",
    }

    xsrf = _extract_xsrf(cookie_str)

    with httpx.Client(verify=False, timeout=60) as client:
        try:
            resp = client.post(
                f"{LOOKER_BASE}/api/4.0/queries/run/json",
                json=query_body,
                headers=_build_headers(cookie_str),
            )
        except httpx.ConnectError as exc:
            raise ConnectionError(
                f"Cannot reach lookersc.walmart.com: {exc}"
            ) from exc

        if resp.status_code == 401:
            raise PermissionError(
                "Looker session expired (HTTP 401). "
                "Click 'Sync Trailer Cookie Now' in the extension popup after visiting supply-chain-ais."
            )

        if resp.status_code == 403:
            if not xsrf:
                raise PermissionError(
                    "Looker rejected the request (HTTP 403): XSRF-TOKEN is missing. "
                    "Click '\U0001f504 Sync Trailer Cookie Now' in the extension popup — "
                    "it reads both rack.session AND XSRF-TOKEN automatically."
                )
            raise PermissionError(
                f"Looker CSRF check failed (HTTP 403) even with XSRF-TOKEN present. "
                f"Try clicking Sync Now again to refresh the cookies. "
                f"Server said: {resp.text[:200]}"
            )

        if resp.status_code != 200:
            raise ConnectionError(
                f"Looker API returned HTTP {resp.status_code}: {resp.text[:300]}"
            )

        body = resp.json()
        if isinstance(body, dict) and "errors" in body:
            raise ValueError(f"Looker API error: {body['errors']}")
        if not isinstance(body, list):
            raise ValueError(
                f"Unexpected response shape ({type(body).__name__}): {str(body)[:200]}"
            )

        trailer_map: dict[str, str] = {}
        for row in body:
            del_raw = row.get(f"{AIS_VIEW}.delivery_number") or ""
            trailer  = row.get(f"{AIS_VIEW}.trailer_id")     or ""
            if not del_raw or not trailer:
                continue
            key = _normalise_delivery_id(del_raw)
            if key:
                trailer_map[key] = str(trailer).strip()

        return trailer_map
