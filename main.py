"""RDC Fill Rate Dashboard - FastAPI Application."""
import os
import sys
import logging
import asyncio
from datetime import datetime
from typing import Optional

# Force UTF-8 stdout/stderr so Unicode chars in print() never crash on Windows
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

from fastapi import FastAPI, Request, HTTPException, UploadFile, File, Form
from fastapi.responses import HTMLResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import minify_html
from dotenv import load_dotenv

from services.data_processor import DataProcessor
from models.schemas import DateRangeRequest, DashboardResponse

try:
    from fetch_gdp import fetch_all_pages, rows_to_dataframe
    GDP_FETCH_AVAILABLE = True
except ImportError:
    GDP_FETCH_AVAILABLE = False

try:
    from fetch_gdp_bq import fetch_all_pages as fetch_all_pages_bq
    from fetch_gdp_bq import rows_to_dataframe as rows_to_dataframe_bq
    BQ_FETCH_AVAILABLE = True
except ImportError:
    BQ_FETCH_AVAILABLE = False

try:
    from fetch_ais import fetch_trailer_map, verify_session as ais_verify
    AIS_FETCH_AVAILABLE = True
except ImportError:
    AIS_FETCH_AVAILABLE = False

try:
    from fetch_gls import fetch_move_history, normalize_move
    GLS_FETCH_AVAILABLE = True
except ImportError:
    GLS_FETCH_AVAILABLE = False

try:
    from fetch_gls_bq import (
        fetch_move_history_bq,
        discover_tables as bq_discover_tables,
        list_table_names as bq_list_table_names,
        is_configured as bq_is_configured,
    )
    GLS_BQ_AVAILABLE = True
except ImportError:
    GLS_BQ_AVAILABLE = False

# DATA_SOURCE: "bigquery" = use BQ tables | "gdp" = use GDP GraphQL API (default)
DATA_SOURCE = os.environ.get("DATA_SOURCE", "gdp").lower()

# GLS_DATASOURCE = "bigquery" → use BQ; anything else → GLS site API
GLS_DATASOURCE = os.environ.get("GLS_DATASOURCE", "api").lower()

# Load environment variables
load_dotenv()

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(
    title="RDC Fill Rate Dashboard",
    description="Analyze RDC Fill Rate exceptions with SLA metrics",
    version="1.0.0"
)

# CORS — allow browser extension (chrome-extension://*) and localhost
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],   # extension origin is chrome-extension://...
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)

# Mount static files
app.mount("/static", StaticFiles(directory="static"), name="static")

# Setup templates
templates = Jinja2Templates(directory="templates")

# Initialize services
data_processor = DataProcessor()

# GDP token from env (set via .env or environment variable)
# _live_token holds the most recent token pushed by the browser extension.
# It takes priority over .env so the extension works without a server restart.
_live_token: str | None = None
_live_token_synced_at: str | None = None

# AIS / Looker cookies — both are required for Looker's CSRF double-submit pattern.
# rack.session  → authenticates the user
# XSRF-TOKEN    → satisfies the CSRF check (must appear in Cookie + X-CSRF-Token header)
_looker_session: str | None = None   # raw rack.session value
_looker_xsrf:    str | None = None   # raw XSRF-TOKEN value
_looker_session_synced_at: str | None = None

# GLS / Move Management credentials (in-memory; refreshed via manual paste or extension)
_gls_token:          str | None = None
_gls_userid:         str | None = None
_gls_jsessionid:     str | None = None
_gls_businessunitid: str        = "7805"
_gls_security_id:    str        = "11307"
_gls_synced_at:      str | None = None

def _get_gdp_token() -> str | None:
    if _live_token:
        return _live_token
    return os.environ.get("SSOTOKEN", "").strip() or None


@app.get("/", response_class=HTMLResponse)
async def root(request: Request):
    """Render main dashboard page."""
    token = _get_gdp_token()
    return templates.TemplateResponse(
        request=request,
        name="index.html",
        context={
            "has_gdp_token": GDP_FETCH_AVAILABLE,
            "token_in_env": bool(token),
        }
    )


@app.get("/test", response_class=HTMLResponse)
async def test_page(request: Request):
    """Test page for debugging file upload."""
    return templates.TemplateResponse(request=request, name="test.html", context={})


@app.get("/simple", response_class=HTMLResponse)
async def simple_page(request: Request):
    """Super simple upload page."""
    return templates.TemplateResponse(request=request, name="simple.html", context={})


@app.post("/api/upload-csv", response_class=HTMLResponse)
async def upload_csv(
    request: Request,
    file: UploadFile = File(...),
    ghd_type: Optional[str] = Form(None),
    miss_reason: Optional[str] = Form(None),
    miss_sub_reason: Optional[str] = Form(None)
):
    """Upload and process CSV file."""
    try:
        # Read file contents
        contents = await file.read()
        
        # Process CSV
        dashboard = data_processor.process_csv_to_dashboard(
            contents,
            ghd_type=ghd_type if ghd_type else None,
            miss_reason=miss_reason if miss_reason else None,
            miss_sub_reason=miss_sub_reason if miss_sub_reason else None
        )
        
        data = dashboard.model_dump()
        data["data_source"] = "csv_upload"

        # Try to extract DC number from the records themselves
        records = data.get("records", [])
        csv_dc = str(records[0].get("dc_number", "—")) if records else "—"

        return templates.TemplateResponse(
            request=request,
            name="dashboard.html",
            context={"data": data, "dc_number": csv_dc}
        )
    
    except Exception as e:
        logger.error(f"Error processing CSV upload: {e}")
        return HTMLResponse(
            content=f'<div class="bg-walmart-red-10 border border-walmart-red-100 rounded-lg p-4 text-walmart-red-100">Error: {str(e)}</div>',
            status_code=500
        )


@app.get("/api/dc-inspector", response_class=JSONResponse)
async def dc_inspector(
    dc_number: int,
    start_date: str,
    end_date: str,
):
    """Sample 1 page per miss_reason group and return unique
    miss_reason + miss_sub_reason combos found. Diagnostic only."""
    if not GDP_FETCH_AVAILABLE:
        return JSONResponse({"error": "GDP fetch not configured"}, status_code=400)
    token = _get_gdp_token()
    if not token:
        return JSONResponse({"error": "No SSOTOKEN"}, status_code=400)

    from fetch_gdp import _build_variables, _headers, GQL_URL, GQL_QUERY, PAGE_SIZE
    import httpx

    REASONS_TO_PROBE = [None, "RECEIPT TIMING", "DC", "RDC WORKLOAD NOT COMPLETE"]
    combos: dict[str, set] = {}

    with httpx.Client(verify=False, timeout=60) as client:
        for reason in REASONS_TO_PROBE:
            variables = _build_variables(start_date, end_date, dc_number, 1,
                                         miss_reason=reason)
            resp = client.post(GQL_URL,
                               json={"query": GQL_QUERY, "variables": variables},
                               headers=_headers(token), timeout=60)
            if resp.status_code != 200:
                continue
            rows = ((resp.json().get("data") or {})
                    .get("operationsMissedCases", {})
                    .get("datas") or [])
            for row in rows:
                mr  = str(row.get("missReason", "") or "").strip()
                msr = str(row.get("missSubReason", "") or "").strip()
                combos.setdefault(mr, set()).add(msr)

    return JSONResponse({
        "dc": dc_number,
        "date_range": f"{start_date} to {end_date}",
        "miss_reason_sub_reason_map": {
            k: sorted(v) for k, v in sorted(combos.items())
        }
    })


@app.post("/api/fetch-gdp", response_class=HTMLResponse)
async def fetch_from_gdp(
    request: Request,
    start_date: str = Form(...),
    end_date: str = Form(...),
    dc_number: int = Form(6070),
    ghd_type: Optional[str] = Form(None),
    miss_reason: Optional[str] = Form(None),
    miss_sub_reason: Optional[str] = Form(None),
    ssotoken: Optional[str] = Form(None),   # user can paste fresh token directly
):
    global _live_token, _live_token_synced_at
    """Fetch data from configured data source (BigQuery or GDP API) and render dashboard."""
    
    # ═══════════════════════════════════════════════════════════════════════════
    # ROUTE 1: BigQuery (service account, no token needed)
    # ═══════════════════════════════════════════════════════════════════════════
    if DATA_SOURCE == "bigquery":
        if not BQ_FETCH_AVAILABLE:
            return HTMLResponse(
                content=(
                    '<div class="bg-red-50 border border-red-300 rounded-lg p-4 text-red-800">'
                    '<strong>BigQuery not configured.</strong><br>'
                    'Install: <code>uv pip install google-cloud-bigquery</code><br>'
                    'Set <code>DATA_SOURCE=bigquery</code> and '
                    '<code>GOOGLE_APPLICATION_CREDENTIALS=path/to/service-account.json</code> in .env'
                    '</div>'
                ),
                status_code=503
            )
        
        try:
            logger.info(
                f"BigQuery fetch: DC {dc_number}  {start_date} -> {end_date}  "
                f"reason={miss_reason or '(all)'}  sub={miss_sub_reason or '(all)'}"
            )
            rows = await asyncio.to_thread(
                fetch_all_pages_bq,
                "",  # No token needed for BQ
                start_date,
                end_date,
                dc_number,
                miss_sub_reason or None,
                miss_reason or None,
            )
            
            if not rows:
                return HTMLResponse(
                    content=(
                        '<div class="bg-yellow-50 border border-yellow-300 rounded-xl p-5 text-yellow-800">'
                        f'<p class="font-bold text-base mb-2">No Records Found</p>'
                        f'<p class="mb-3">DC <strong>{dc_number}</strong> returned zero records '
                        f'from BigQuery between <strong>{start_date}</strong> and <strong>{end_date}</strong>.</p>'
                        '<p class="font-semibold mb-1">Possible reasons:</p>'
                        '<ul class="list-disc list-inside space-y-1 text-sm ml-2">'
                        '<li>No misses matching these criteria</li>'
                        '<li>Data not loaded yet (BQ tables update daily)</li>'
                        '<li>Check AD group access: <code>gcp-sc-obsl-read</code></li>'
                        '</ul>'
                        '</div>'
                    ),
                    status_code=200
                )
            
            df = rows_to_dataframe_bq(rows)
            dashboard = data_processor.process_df_to_dashboard(
                df,
                ghd_type=ghd_type or None,
                miss_reason=miss_reason or None,
                miss_sub_reason=miss_sub_reason or None
            )
            
            data = dashboard.model_dump()
            data["data_source"] = "bigquery"
            
            logger.info(f"BigQuery fetch complete: {len(rows):,} rows, DC {dc_number}")
            return templates.TemplateResponse(
                request=request,
                name="dashboard.html",
                context={"data": data, "dc_number": dc_number}
            )
        
        except Exception as exc:
            logger.error(f"BigQuery fetch error: {exc}", exc_info=True)
            error_msg = str(exc)
            if "403" in error_msg or "permission" in error_msg.lower():
                error_detail = (
                    '<div class="bg-red-50 border-2 border-red-400 rounded-xl p-6 text-red-800">'
                    '<p class="font-bold text-lg mb-2">BigQuery Access Denied (403)</p>'
                    '<p class="mb-3">You don\'t have permission to query these tables.</p>'
                    '<p class="font-semibold mb-1">Request access:</p>'
                    '<ol class="list-decimal list-inside space-y-1 text-sm ml-2">'
                    '<li>Go to <strong>ServiceNow</strong> or your access request portal</li>'
                    '<li>Request AD group: <strong><code>gcp-sc-obsl-read</code></strong></li>'
                    '<li>Justification: "Need OBSL RCA data for RDC operations dashboard"</li>'
                    '<li>Wait for approval (usually 1-2 business days)</li>'
                    '</ol>'
                    '<p class="mt-3 text-sm">'
                    'Reference: <a href="https://confluence.walmart.com/display/SUPPLYCH/OBSL+RCA+Consumption+Table" '
                    'class="underline text-blue-700" target="_blank">OBSL RCA Docs</a>'
                    '</p>'
                    '</div>'
                )
            else:
                error_detail = (
                    f'<div class="bg-red-50 border border-red-300 rounded-lg p-4 text-red-800">'
                    f'<strong>BigQuery error:</strong> {exc}</div>'
                )
            return HTMLResponse(content=error_detail, status_code=500)
    
    # ═══════════════════════════════════════════════════════════════════════════
    # ROUTE 2: GDP GraphQL API (requires SSOTOKEN)
    # ═══════════════════════════════════════════════════════════════════════════
    if not GDP_FETCH_AVAILABLE:
        return HTMLResponse(
            content='<div class="bg-yellow-50 border border-yellow-300 rounded-lg p-4 text-yellow-800">GDP direct fetch is not configured. Please upload a CSV file instead.</div>',
            status_code=200
        )
    # Prefer the token the user pasted; fall back to env var.
    # If a fresh token was pasted, persist it as _live_token so subsequent
    # auto-fetches and the extension status both reflect the new value.
    pasted = (ssotoken or "").strip()
    token  = pasted or _get_gdp_token()
    if pasted:
        _live_token           = pasted
        _live_token_synced_at = datetime.now().isoformat()
        logger.info(f"GDP token updated via form paste  preview={pasted[:20]}...")
    if not token:
        return HTMLResponse(
            content=(
                '<div class="bg-red-50 border border-red-300 rounded-lg p-4 text-red-800">'
                '<strong>No SSOTOKEN found.</strong> Paste your token in the GDP form '
                'or set <code>SSOTOKEN</code> in <code>.env</code>.</div>'
            ),
            status_code=503
        )

    try:
        logger.info(
            f"GDP fetch: DC {dc_number}  {start_date} -> {end_date}  "
            f"api_reason={miss_reason or '(all)'}  "
            f"client_sub={miss_sub_reason or '(all)'}"
        )
        rows = await asyncio.to_thread(
            fetch_all_pages, token, start_date, end_date, dc_number,
            miss_sub_reason or None,
            miss_reason or None,
        )

        if not rows:
            # Build an active-filters notice if any filters were applied
            active = []
            if miss_sub_reason: active.append(f"Sub Reason = <strong>{miss_sub_reason}</strong>")
            if miss_reason:     active.append(f"Miss Reason = <strong>{miss_reason}</strong>")
            if ghd_type:        active.append(f"GHD Type = <strong>{ghd_type}</strong>")

            filter_warning = (
                '<div class="bg-red-50 border border-red-300 rounded-lg p-3 mt-3 text-red-800 text-sm">'
                '<p class="font-bold mb-1">Active filters may be hiding data:</p>'
                '<ul class="list-disc list-inside ml-2">'
                + "".join(f"<li>{f}</li>" for f in active) +
                '</ul>'
                '<p class="mt-2">Try clearing all filters and fetching again — '
                'those exceptions may exist under a different reason category.</p>'
                '</div>'
            ) if active else (
                '<p class="text-sm mt-3">'
                'No filters were active. Try a prior week or a broader date range to confirm.</p>'
            )

            icon = ''
            return HTMLResponse(
                content=(
                    '<div class="bg-yellow-50 border border-yellow-300 rounded-xl p-5 text-yellow-800">'
                    f'<p class="font-bold text-base mb-2">No Records Found</p>'
                    f'<p class="mb-3">DC <strong>{dc_number}</strong> returned zero records '
                    f'between <strong>{start_date}</strong> and <strong>{end_date}</strong>.</p>'
                    '<p class="font-semibold mb-1">This could mean:</p>'
                    '<ul class="list-disc list-inside space-y-1 text-sm ml-2">'
                    '<li>DC had no misses matching these criteria for this period</li>'
                    '<li>GDP data has not been published yet for this date range '
                    '(typically available 1&ndash;2 days after the week closes)</li>'
                    '<li>The date range is outside the GDP data retention window</li>'
                    '</ul>'
                    + filter_warning +
                    '</div>'
                ),
                status_code=200
            )

        df = rows_to_dataframe(rows)
        dashboard = data_processor.process_df_to_dashboard(
            df,
            ghd_type=ghd_type or None,
            miss_reason=miss_reason or None,
            miss_sub_reason=miss_sub_reason or None
        )

        data = dashboard.model_dump()
        data["data_source"] = "gdp_ops"

        logger.info(f"GDP fetch complete: {len(rows):,} rows, DC {dc_number}")
        return templates.TemplateResponse(
            request=request,
            name="dashboard.html",
            context={"data": data, "dc_number": dc_number}
        )

    except PermissionError as exc:
        logger.warning(f"GDP 401: {exc}")
        return HTMLResponse(
            content=(
                '<div class="bg-red-50 border-2 border-red-400 rounded-xl p-6 text-red-800">'
                '<p class="font-bold text-lg mb-2">GDP Token Expired (401 Unauthorized)</p>'
                '<p class="mb-3">Your SSOTOKEN is no longer valid. GDP session tokens expire frequently.</p>'
                '<p class="font-semibold mb-1">Get a fresh token in 30 seconds:</p>'
                '<ol class="list-decimal list-inside space-y-1 text-sm ml-2">'
                '<li>Open <a href="https://gdp.walmart.com" target="_blank" class="underline text-blue-700">gdp.walmart.com</a> in your browser</li>'
                '<li>Press <strong>F12</strong> → go to the <strong>Network</strong> tab</li>'
                '<li>Click any request to the API (e.g. a filter or page load)</li>'
                '<li>Find the <strong><code>ssotoken</code></strong> request header — copy that value</li>'
                '<li>Paste it into the <strong>SSOTOKEN</strong> field on the form and try again</li>'
                '</ol>'
                '</div>'
            ),
            status_code=200
        )

    except Exception as exc:
        logger.error(f"GDP fetch error: {exc}", exc_info=True)
        return HTMLResponse(
            content=(
                f'<div class="bg-red-50 border border-red-300 rounded-lg p-4 text-red-800">'
                f'<strong>GDP fetch failed:</strong> {exc}</div>'
            ),
            status_code=500
        )


@app.post("/api/validate-csv-vs-gdp")
async def validate_csv_vs_gdp(
    csv_path: str = Form(...),
    miss_sub_reason: str = Form("PUTAWAY SLA"),
    ssotoken: Optional[str] = Form(None),
):
    """Validate a manually-downloaded GDP CSV against a live GDP API pull.

    This endpoint is meant for local use only (it reads a local file path).
    It uses the in-memory token synced by the browser extension.
    """
    if not GDP_FETCH_AVAILABLE:
        return JSONResponse({"error": "GDP fetch not configured"}, status_code=400)

    token = _get_gdp_token()
    if not token:
        return JSONResponse({"error": "No live SSOTOKEN. Refresh via extension."}, status_code=400)

    try:
        import pandas as pd
        from services.validator import infer_dc_and_window, diff_report

        csv_df = pd.read_csv(csv_path)
        dc, start, end = infer_dc_and_window(csv_df)

        rows = await asyncio.to_thread(
            fetch_all_pages, token, start, end, dc,
            miss_sub_reason,
            None,
        )
        gdp_df_raw = rows_to_dataframe(rows)
        gdp_df_deduped = data_processor.deduplicate_api_df(gdp_df_raw)
        gdp_df = data_processor.filter_data(gdp_df_deduped, None, None, miss_sub_reason)

        report = diff_report(csv_df, gdp_df)
        report["window"] = {"dc": dc, "start": start, "end": end, "miss_sub_reason": miss_sub_reason}
        report["dedup_note"] = (
            f"GDP API raw rows: {len(gdp_df_raw):,} -> after dedup: {len(gdp_df_deduped):,} "
            f"(removed {len(gdp_df_raw) - len(gdp_df_deduped):,} duplicates)"
        )
        return JSONResponse(report)

    except FileNotFoundError:
        return JSONResponse({"error": f"File not found: {csv_path}"}, status_code=400)
    except Exception as exc:
        logger.error(f"validate-csv-vs-gdp error: {exc}", exc_info=True)
        return JSONResponse({"error": str(exc)}, status_code=500)


@app.get("/api/health")
async def health_check():
    """Health check endpoint."""
    health_info = {
        "status": "healthy",
        "data_source": DATA_SOURCE,
        "timestamp": datetime.now().isoformat(),
    }
    
    if DATA_SOURCE == "bigquery":
        health_info["bq_available"] = BQ_FETCH_AVAILABLE
        if BQ_FETCH_AVAILABLE:
            creds_path = os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
            health_info["bq_credentials_set"] = bool(creds_path)
            health_info["bq_credentials_exist"] = Path(creds_path).exists() if creds_path else False
    else:
        health_info["gdp_available"] = GDP_FETCH_AVAILABLE
        health_info["gdp_token_configured"] = bool(_get_gdp_token())
    
    return health_info


@app.post("/export-html")
async def export_html(request: Request):
    """Render a fully self-contained dashboard HTML file for sharing.

    The browser POSTs the live dashboard payload (same JSON that was used
    to build the interactive view).  We re-render it into export.html and
    return it as a downloadable attachment — no server state required.
    """
    try:
        payload    = await request.json()
        data       = payload.get("data")       or {}
        dc_number  = payload.get("dc_number")  or "—"
        exported_at = datetime.now().strftime("%B %d, %Y  %I:%M %p")

        html_response = templates.TemplateResponse(
            request=request,
            name="export.html",
            context={
                "data":        data,
                "dc_number":   dc_number,
                "exported_at": exported_at,
            },
        )
        html = html_response.body.decode("utf-8")

        html = minify_html.minify(
            html,
            minify_js=True,
            minify_css=True,
            remove_processing_instructions=True,
        )

        date_slug = datetime.now().strftime("%Y%m%d_%H%M")
        filename  = f"RDC_FillRate_DC{dc_number}_{date_slug}.html"

        return Response(
            content=html,
            media_type="text/html",
            headers={"Content-Disposition": f'attachment; filename="{filename}"'},
        )
    except Exception as exc:
        logger.error(f"export-html error: {exc}", exc_info=True)
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/api/update-token")
async def update_token(payload: dict):
    """Receive a fresh SSOTOKEN from the browser extension.

    The extension POSTs {token, synced_at} whenever it sees a request
    to api.obsl.walmart.com — no user action required.
    """
    global _live_token, _live_token_synced_at
    token = (payload.get("token") or "").strip()
    if not token:
        raise HTTPException(status_code=400, detail="token field is required")

    _live_token          = token
    _live_token_synced_at = payload.get("synced_at") or datetime.now().isoformat()

    logger.info(f"Extension synced token  preview={token[:20]}...  at={_live_token_synced_at}")
    return {"status": "ok", "preview": token[:20] + "..."}


@app.get("/api/token-status")
async def token_status():
    """Let the extension popup query whether the dashboard has a live token."""
    token     = _live_token
    synced_at = _live_token_synced_at
    age_s     = None
    if synced_at:
        try:
            from datetime import timezone
            synced_dt = datetime.fromisoformat(synced_at)
            # Make both offset-aware for safe subtraction
            if synced_dt.tzinfo is None:
                synced_dt = synced_dt.replace(tzinfo=timezone.utc)
            age_s = (datetime.now(timezone.utc) - synced_dt).total_seconds()
        except Exception:
            pass
    return {
        "token_set":        bool(token),
        "token_preview":    (token[:20] + "...") if token else None,
        "last_synced_at":   synced_at,
        "token_age_seconds": age_s,
        "source":           "extension" if _live_token else ("env" if os.environ.get("SSOTOKEN") else "none"),
    }


# ── AIS / Looker Trailer Lookup ──────────────────────────────────────────────

@app.post("/api/update-looker-session")
async def update_looker_session(payload: dict):
    """Store the Looker rack.session + XSRF-TOKEN cookies for AIS trailer lookups."""
    global _looker_session, _looker_xsrf, _looker_session_synced_at
    if not AIS_FETCH_AVAILABLE:
        raise HTTPException(status_code=501, detail="fetch_ais module not available")

    session = (payload.get("session") or "").strip()
    xsrf    = (payload.get("xsrf_token") or "").strip()

    # Tolerate 'rack.session=...' prefix if someone pastes the full pair
    if session.lower().startswith("rack.session="):
        session = session.split("=", 1)[1].strip()
    if not session:
        raise HTTPException(status_code=400, detail="session cookie value is empty")

    _looker_session = session
    _looker_xsrf    = xsrf or None
    _looker_session_synced_at = datetime.now().isoformat()
    logger.info(
        f"AIS cookies saved — session preview={session[:20]}...  xsrf={'yes' if xsrf else 'MISSING'}"
    )
    return {"ok": True, "saved_at": _looker_session_synced_at, "xsrf_found": bool(xsrf)}


@app.get("/api/looker-status")
async def looker_status():
    """Return whether Looker cookies are stored (no live ping)."""
    return {
        "session_set": bool(_looker_session),
        "xsrf_set":    bool(_looker_xsrf),
        "saved_at":    _looker_session_synced_at,
        "available":   AIS_FETCH_AVAILABLE,
    }


class TrailerLookupRequest(BaseModel):
    dc_number:  int
    start_date: str   # YYYY-MM-DD
    end_date:   str   # YYYY-MM-DD


@app.post("/api/lookup-trailers")
async def lookup_trailers(req: TrailerLookupRequest):
    """Query AIS / Looker for trailer IDs and return a delivery→trailer map."""
    if not AIS_FETCH_AVAILABLE:
        raise HTTPException(status_code=501, detail="fetch_ais module not installed")
    if not _looker_session:
        raise HTTPException(
            status_code=400,
            detail="No Looker session cookie saved. Paste your rack.session in the AIS panel.",
        )
    # Build the full cookie string Looker needs for its CSRF double-submit check
    cookie_str = f"rack.session={_looker_session}"
    if _looker_xsrf:
        cookie_str += f"; XSRF-TOKEN={_looker_xsrf}"
    else:
        logger.warning("AIS lookup: XSRF-TOKEN not set — Looker may reject with 403")
    try:
        trailer_map = await asyncio.get_event_loop().run_in_executor(
            None,
            fetch_trailer_map,
            cookie_str,
            req.dc_number,
            req.start_date,
            req.end_date,
        )
    except PermissionError as exc:
        raise HTTPException(status_code=401, detail=str(exc))
    except (ConnectionError, ValueError) as exc:
        raise HTTPException(status_code=502, detail=str(exc))
    logger.info(
        f"AIS trailer lookup DC={req.dc_number} "
        f"{req.start_date}→{req.end_date}: {len(trailer_map)} trailers found"
    )
    return {"trailer_map": trailer_map, "count": len(trailer_map)}


# ── GLS Move Management ──────────────────────────────────────────────────────

class GLSSessionPayload(BaseModel):
    """Manual-paste / legacy form payload (field names match the HTML form)."""
    wmt_token:      str
    wmt_userid:     str
    jsessionid:     str
    businessunitid: str = "7805"
    security_id:    str = "11307"


class GLSExtensionPayload(BaseModel):
    """Payload pushed by the browser extension (field names it actually sends)."""
    token:       str
    user_id:     str        = ""
    bu_id:       str        = "7805"
    security_id: str        = "11307"
    jsessionid:  str        = ""   # filled by cookie capture in background.js
    synced_at:   str | None = None


def _apply_gls_creds(
    token: str,
    userid: str,
    jsessionid: str,
    businessunitid: str,
    security_id: str,
) -> None:
    """Single source of truth for writing GLS state globals."""
    global _gls_token, _gls_userid, _gls_jsessionid
    global _gls_businessunitid, _gls_security_id, _gls_synced_at
    _gls_token          = token.strip()
    _gls_userid         = userid.strip()
    _gls_jsessionid     = jsessionid.strip()
    _gls_businessunitid = businessunitid.strip() or "7805"
    _gls_security_id    = security_id.strip()    or "11307"
    _gls_synced_at      = datetime.now().isoformat()
    logger.info(
        "GLS creds updated: userid=%s  jsessionid=%s  token_preview=%s…",
        _gls_userid,
        "set" if _gls_jsessionid else "MISSING",
        _gls_token[:16],
    )


@app.post("/api/update-gls-session")
async def update_gls_session(payload: GLSSessionPayload):
    """Store GLS credentials from the manual-paste form in the dashboard UI."""
    _apply_gls_creds(
        payload.wmt_token,
        payload.wmt_userid,
        payload.jsessionid,
        payload.businessunitid,
        payload.security_id,
    )
    return {"status": "ok", "userid": _gls_userid, "saved_at": _gls_synced_at}


@app.post("/api/update-gls-token")
async def update_gls_token(payload: GLSExtensionPayload):
    """Store GLS credentials pushed by the browser extension.

    This endpoint exists because the extension sends different field names
    than the manual-paste form (token vs wmt_token, user_id vs wmt_userid, etc.).
    JSESSIONID is optional here — the extension reads it via chrome.cookies
    and includes it when available; if absent, the previous value is retained.
    """
    jsessionid = payload.jsessionid or _gls_jsessionid or ""
    _apply_gls_creds(
        payload.token,
        payload.user_id,
        jsessionid,
        payload.bu_id,
        payload.security_id,
    )
    return {"status": "ok", "userid": _gls_userid, "jsessionid_set": bool(jsessionid), "saved_at": _gls_synced_at}


@app.get("/api/gls-status")
async def gls_status():
    """Return whether GLS credentials are stored (no live ping)."""
    return {
        "token_set":   bool(_gls_token),
        "user_id":     _gls_userid,          # popup reads data.user_id
        "session_set": bool(_gls_jsessionid), # popup reads data.session_set
        "saved_at":    _gls_synced_at,
        "available":   GLS_FETCH_AVAILABLE,
    }


class GLSLookupRequest(BaseModel):
    container_ids: list[str]
    start_date:    str           # YYYY-MM-DD
    end_date:      str           # YYYY-MM-DD
    dc_number:     int = 6070


@app.post("/api/lookup-gls")
async def lookup_gls(req: GLSLookupRequest):
    """Proxy a GLS moves/search request. Uses BigQuery when GLS_DATASOURCE=bigquery."""

    # ── BigQuery path ──────────────────────────────────────────────────────────
    if GLS_DATASOURCE == "bigquery":
        if not GLS_BQ_AVAILABLE:
            raise HTTPException(status_code=501, detail="fetch_gls_bq module not available.")
        if not bq_is_configured():
            raise HTTPException(
                status_code=400,
                detail=(
                    "GLS BigQuery is enabled but GLS_BQ_MOVE_TABLE is not set. "
                    "Call GET /api/gls-bq-discover to find the right table name, "
                    "then set GLS_BQ_MOVE_TABLE=<name> in your .env."
                ),
            )
        try:
            moves = await asyncio.to_thread(
                fetch_move_history_bq,
                req.container_ids,
                req.start_date,
                req.end_date,
                req.dc_number,
            )
            logger.info(
                "GLS BQ lookup: %d IDs → %d rows  (%s→%s)",
                len(req.container_ids), len(moves), req.start_date, req.end_date,
            )
            return {"moves": moves, "count": len(moves), "source": "bigquery"}
        except RuntimeError as exc:
            raise HTTPException(status_code=500, detail=str(exc))

    # ── GLS site API path (default) ────────────────────────────────────────────
    if not GLS_FETCH_AVAILABLE:
        raise HTTPException(status_code=501, detail="GLS client module not available.")
    if not _gls_token:
        raise HTTPException(
            status_code=400,
            detail="No GLS WMT-Token saved. Paste your credentials in the GLS panel.",
        )
    if not _gls_jsessionid:
        logger.warning("GLS lookup: JSESSIONID not set; attempting with WMT-Token only.")
    try:
        raw_moves = await asyncio.to_thread(
            fetch_move_history,
            _gls_token,
            _gls_userid or "",
            _gls_jsessionid,
            _gls_businessunitid,
            _gls_security_id,
            req.container_ids,
            req.start_date,
            req.end_date,
            req.dc_number,
        )
        _debug_log: list = []
        moves = [
            normalize_move(m, _debug_logged=(_debug_log if i == 0 else None))
            for i, m in enumerate(raw_moves)
        ]
        logger.info(
            "GLS lookup: %d container IDs → %d moves  (%s→%s)",
            len(req.container_ids), len(moves), req.start_date, req.end_date,
        )
        return {"moves": moves, "count": len(moves), "source": "api"}
    except PermissionError as exc:
        raise HTTPException(status_code=401, detail=str(exc))
    except (ConnectionError, ValueError) as exc:
        raise HTTPException(status_code=502, detail=str(exc))


@app.get("/api/gls-bq-discover")
async def gls_bq_discover(dataset: str | None = None, names_only: bool = False):
    """Discover BigQuery tables available in the supply-chain datasets.

    Query params:
      dataset    - optional dataset filter (bytms | conf_ship | infmx)
      names_only - if true, return only table names without schemas (fast)

    Use this to find the right table name, then set GLS_BQ_MOVE_TABLE in .env.
    """
    if not GLS_BQ_AVAILABLE:
        raise HTTPException(status_code=501, detail="fetch_gls_bq module not available. Install google-cloud-bigquery.")

    from fetch_gls_bq import DATASET_BYTMS, DATASET_CONF_SHIP, DATASET_INFMX  # noqa: PLC0415
    ds_map = {"bytms": DATASET_BYTMS, "conf_ship": DATASET_CONF_SHIP, "infmx": DATASET_INFMX}
    ds_filter = ds_map.get((dataset or "").lower())

    try:
        if names_only:
            result = await asyncio.to_thread(bq_list_table_names)
        else:
            result = await asyncio.to_thread(bq_discover_tables, ds_filter)
        return {
            "status":      "ok",
            "datasource":  GLS_DATASOURCE,
            "bq_configured": GLS_BQ_AVAILABLE and bq_is_configured(),
            "tables":      result,
        }
    except Exception as exc:  # noqa: BLE001
        raise HTTPException(status_code=500, detail=str(exc))


@app.get("/api/filters")
async def get_filter_options():
    """Get available filter options."""
    return {
        "ghd_types": ["BREAKPACK", "CONVEYABLE"],
        "miss_reasons": [
            "DC OPS",
            "RDC WORKLOAD NOT COMPLETE",
            "RECEIPT TIMING"
        ],
        "miss_sub_reasons": [
            "Frozen Slot",
            "RDC Voids",
            "RDC WORKLOAD NOT COMPLETE",
            "Putaway SLA",
            "Unload SLA Drop",
            "Unload SLA Live"
        ]
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True
    )
