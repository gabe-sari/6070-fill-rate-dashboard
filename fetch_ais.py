"""Fetch YMS Gate Summary (trailer IDs) from the AIS Looker instance.

Auth uses the browser's ``rack.session`` cookie from an active session at
``gdp.walmart.com/supply-chain-ais`` (backed by ``lookersc.walmart.com``).

How to get the cookie
---------------------
1. Go to https://gdp.walmart.com/supply-chain-ais
2. Press F12  →  Application tab
3. Cookies  →  lookersc.walmart.com
4. Copy the value of  ``rack.session``
5. Paste it into the AIS Cookie field in the dashboard sidebar

Flow
----
1. GET  /api/4.0/session  →  establish session & extract XSRF token
2. POST /api/4.0/queries/run/json  →  fetch yms_gate_summary rows
3. Return ``{delivery_id_str: trailer_id_str}`` lookup dict.

The caller joins this dict against fill rate ``Delivery Id``
(already normalised to int-string form, e.g. ``"38843501"``).
"""
import warnings
import httpx

warnings.filterwarnings("ignore")

LOOKER_BASE = "https://lookersc.walmart.com"
AIS_MODEL   = "ais_bq_model"
AIS_VIEW    = "yms_gate_summary"

# How many days before/after the requested range to widen the query.
# Trailers sometimes arrive a few days before the fill-rate review date.
_PAD_DAYS = 3


def _base_headers(rack_session: str, xsrf: str = "") -> dict:
    cookie = f"rack.session={rack_session}"
    if xsrf:
        cookie += f"; XSRF-TOKEN={xsrf}"
    h = {
        "accept":           "application/json, text/javascript, */*; q=0.01",
        "accept-language":  "en-US,en;q=0.9",
        "content-type":     "application/json",
        "origin":           LOOKER_BASE,
        "referer":          f"{LOOKER_BASE}/",
        "cookie":           cookie,
        "x-requested-with": "XMLHttpRequest",
    }
    if xsrf:
        h["x-csrf-token"] = xsrf
    return h


def _extract_xsrf(resp: httpx.Response) -> str:
    """Pull XSRF-TOKEN from response cookies or Set-Cookie header."""
    token = resp.cookies.get("XSRF-TOKEN") or ""
    if not token:
        for val in resp.headers.get_list("set-cookie"):
            if "XSRF-TOKEN=" in val:
                token = val.split("XSRF-TOKEN=")[1].split(";")[0].strip()
                break
    return token


def _normalise_delivery_id(raw) -> str | None:
    """Convert '38843501.0' or 38843501.0 → '38843501'. Returns None on failure."""
    s = str(raw).strip()
    if not s or s.lower() in ("nan", "none", ""):
        return None
    try:
        return str(int(float(s)))
    except (ValueError, TypeError):
        return s or None


def verify_session(rack_session: str) -> dict:
    """Quick health-check: GET /api/4.0/session and return status dict.

    Returns:
        {"ok": True,  "user": "jane.doe@walmart.com", "xsrf": "<token>"}
      or
        {"ok": False, "error": "...human-readable message..."}
    """
    with httpx.Client(verify=False, timeout=20) as client:
        try:
            resp = client.get(
                f"{LOOKER_BASE}/api/4.0/session",
                headers=_base_headers(rack_session),
            )
        except httpx.ConnectError as exc:
            return {"ok": False, "error": f"Cannot reach lookersc.walmart.com: {exc}"}

        if resp.status_code == 401:
            return {
                "ok": False,
                "error": (
                    "Session expired (HTTP 401). Get a fresh cookie: "
                    "F12 → Application → Cookies → lookersc.walmart.com → "
                    "copy rack.session."
                ),
            }
        if resp.status_code not in (200, 204):
            return {"ok": False, "error": f"Looker returned HTTP {resp.status_code}"}

        xsrf = _extract_xsrf(resp)
        body = resp.json() if resp.content else {}
        user = body.get("user_attribute_values", {})
        # Looker /session doesn't always return the email; just confirm it's live
        return {"ok": True, "user": body.get("sudo_user_id", "authenticated"), "xsrf": xsrf}


def fetch_trailer_map(
    rack_session: str,
    dc_number: int | str,
    start_date: str,   # YYYY-MM-DD
    end_date: str,     # YYYY-MM-DD
) -> dict[str, str]:
    """Query AIS and return ``{delivery_id: trailer_id}`` for DC + date range.

    The date range is padded by ``_PAD_DAYS`` on each side so trailers that
    arrived slightly before the fill-rate review week are still captured.

    Raises:
        PermissionError  – session expired or access denied
        ConnectionError  – network / HTTP error
        ValueError       – unexpected API response shape
    """
    from datetime import datetime, timedelta

    # Pad the date range so we catch trailers that arrived before review week
    try:
        start_dt = datetime.strptime(start_date, "%Y-%m-%d") - timedelta(days=_PAD_DAYS)
        end_dt   = datetime.strptime(end_date,   "%Y-%m-%d") + timedelta(days=_PAD_DAYS)
    except ValueError:
        start_dt = datetime.today() - timedelta(days=7 + _PAD_DAYS)
        end_dt   = datetime.today() + timedelta(days=_PAD_DAYS)

    # Looker date filter format: "YYYY/MM/DD to YYYY/MM/DD"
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

    with httpx.Client(verify=False, timeout=60) as client:
        # Step 1 — get XSRF token so POST doesn't get rejected
        try:
            sess_resp = client.get(
                f"{LOOKER_BASE}/api/4.0/session",
                headers=_base_headers(rack_session),
            )
        except httpx.ConnectError as exc:
            raise ConnectionError(f"Cannot reach lookersc.walmart.com: {exc}") from exc

        if sess_resp.status_code == 401:
            raise PermissionError(
                "Looker session expired (HTTP 401). "
                "Get a fresh cookie: F12 → Application → Cookies → "
                "lookersc.walmart.com → copy rack.session."
            )

        xsrf = _extract_xsrf(sess_resp)

        # Step 2 — run the query
        resp = client.post(
            f"{LOOKER_BASE}/api/4.0/queries/run/json",
            json=query_body,
            headers=_base_headers(rack_session, xsrf),
        )

        if resp.status_code == 401:
            raise PermissionError(
                "Looker session expired (HTTP 401). Refresh your rack.session cookie."
            )
        if resp.status_code == 403:
            raise PermissionError(
                f"Looker access denied (HTTP 403). "
                f"Response: {resp.text[:300]}"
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
                f"Unexpected Looker response shape ({type(body).__name__}): "
                f"{str(body)[:200]}"
            )

        # Build lookup dict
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
