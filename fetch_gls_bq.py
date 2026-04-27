"""Fetch GLS / move-management data from BigQuery (Walmart EDW).

Replaces the direct GLS site API calls in fetch_gls.py with BigQuery queries
against the Blue Yonder TMS and Confirmed Shipment datasets.

Access requirements
-------------------
You need TWO AD groups (compute/storage separation model):
  - gcp-prod-us-supply-chain-noncat-reader  → read data in wmt-edw-prod  ✅
  - gcp-edw-sandbox-user                   → run jobs in wmt-edw-sandbox ⏳

Before querying, authenticate:
    gcloud auth application-default login
    gcloud config set project wmt-edw-sandbox

Datasets (all under wmt-edw-prod)
----------------------------------
  US_SUPPLY_CHAIN_BYTMS_NONCAT_VM    Blue Yonder TMS / GLS Move Management
  US_SUPPLY_CHAIN_CONF_SHIP_NONCAT_VM Confirmed Shipment fill rate metrics
  US_SUPPLY_CHAIN_DC_INFMX_NONCAT_VM  DC Informix operations

Call discover_tables() to list every table + schema in all three datasets.
Once you identify the right table(s), set MOVE_TABLE / SHIP_TABLE below.
"""
from __future__ import annotations

import logging
import os
from datetime import date, datetime
from typing import Any

logger = logging.getLogger(__name__)

# ── Configuration ─────────────────────────────────────────────────────────────
#   billing project = where query jobs are billed (needs bigquery.jobUser)
#   data project    = where the tables live (needs bigquery.dataViewer)
BQ_BILLING_PROJECT = os.environ.get("BQ_BILLING_PROJECT", "wmt-edw-sandbox")
BQ_DATA_PROJECT    = os.environ.get("BQ_DATA_PROJECT",    "wmt-edw-prod")

DATASET_BYTMS      = f"{BQ_DATA_PROJECT}.US_SUPPLY_CHAIN_BYTMS_NONCAT_VM"
DATASET_CONF_SHIP  = f"{BQ_DATA_PROJECT}.US_SUPPLY_CHAIN_CONF_SHIP_NONCAT_VM"
DATASET_INFMX      = f"{BQ_DATA_PROJECT}.US_SUPPLY_CHAIN_DC_INFMX_NONCAT_VM"

# ── Set these once you've run discover_tables() and identified the right ones ──
# Leave as None to get a clear ConfigurationError instead of a silent wrong-table query.
MOVE_TABLE = os.environ.get("GLS_BQ_MOVE_TABLE")   # e.g. "BYTMS_MOVE_HDR_VM"
SHIP_TABLE = os.environ.get("GLS_BQ_SHIP_TABLE")   # e.g. "CONF_SHIP_DTL_VM"


# ── BQ client factory ─────────────────────────────────────────────────────────

def _client():
    """Return an authenticated BigQuery client using Application Default Credentials."""
    try:
        from google.cloud import bigquery  # noqa: PLC0415
    except ImportError as exc:
        raise RuntimeError(
            "google-cloud-bigquery not installed. Run:\n"
            "  uv pip install google-cloud-bigquery db-dtypes "
            "--index-url https://pypi.ci.artifacts.walmart.com/artifactory/api/pypi/"
            "external-pypi/simple --allow-insecure-host pypi.ci.artifacts.walmart.com"
        ) from exc

    return bigquery.Client(project=BQ_BILLING_PROJECT)


# ── Discovery ─────────────────────────────────────────────────────────────────

def discover_tables(dataset_id: str | None = None) -> dict[str, list[dict]]:
    """List all tables + schemas across the supply-chain datasets.

    Returns a dict of {dataset_id: [{"table": ..., "columns": [...]}]}.
    Call this once to identify the right tables, then set MOVE_TABLE / SHIP_TABLE.

    Args:
        dataset_id: Optional specific dataset (e.g. DATASET_BYTMS).
                    Defaults to all three datasets.

    Example:
        import json
        from fetch_gls_bq import discover_tables
        result = discover_tables()
        print(json.dumps(result, indent=2, default=str))
    """
    from google.cloud import bigquery  # noqa: PLC0415

    client   = _client()
    datasets = [dataset_id] if dataset_id else [DATASET_BYTMS, DATASET_CONF_SHIP, DATASET_INFMX]
    out: dict[str, list[dict]] = {}

    for ds in datasets:
        project, dataset = ds.split(".", 1)
        logger.info("Discovering tables in %s …", ds)
        tables_info = []

        try:
            bq_tables = list(client.list_tables(f"{project}.{dataset}"))
            logger.info("  Found %d tables", len(bq_tables))

            for tbl in bq_tables:
                ref    = client.get_table(tbl.reference)
                schema = [
                    {
                        "name":        f.name,
                        "type":        f.field_type,
                        "description": f.description or "",
                    }
                    for f in ref.schema
                ]
                # Peek at a few rows to check non-emptiness
                sample_sql = (
                    f"SELECT * FROM `{project}.{dataset}.{tbl.table_id}` LIMIT 3"
                )
                try:
                    rows = list(client.query(sample_sql).result())
                    sample = [dict(r) for r in rows]
                except Exception as exc:  # noqa: BLE001
                    sample = [{"_error": str(exc)}]

                tables_info.append({
                    "table":      tbl.table_id,
                    "num_rows":   ref.num_rows,
                    "schema":     schema,
                    "sample":     sample,
                })
        except Exception as exc:  # noqa: BLE001
            tables_info.append({"_error": str(exc)})

        out[ds] = tables_info

    return out


def list_table_names() -> dict[str, list[str]]:
    """Lightweight version — just table names, no schema fetch. Fast to run."""
    from google.cloud import bigquery  # noqa: PLC0415

    client   = _client()
    datasets = [DATASET_BYTMS, DATASET_CONF_SHIP, DATASET_INFMX]
    out: dict[str, list[str]] = {}

    for ds in datasets:
        project, dataset = ds.split(".", 1)
        try:
            tables = list(client.list_tables(f"{project}.{dataset}"))
            out[ds] = [t.table_id for t in tables]
            logger.info("%s → %s", ds, out[ds])
        except Exception as exc:  # noqa: BLE001
            out[ds] = [f"ERROR: {exc}"]

    return out


# ── Main fetch ────────────────────────────────────────────────────────────────

def fetch_move_history_bq(
    container_ids: list[str],
    start_date: str,          # "YYYY-MM-DD"
    end_date:   str,          # "YYYY-MM-DD"
    dc_number:  int | str = 6070,
) -> list[dict[str, Any]]:
    """Fetch GLS move history from BigQuery — drop-in replacement for fetch_gls.py.

    Args:
        container_ids: 10-digit container tag IDs.
        start_date:    Window start as "YYYY-MM-DD".
        end_date:      Window end   as "YYYY-MM-DD".
        dc_number:     Distribution center number (default 6070).

    Returns:
        List of normalized move dicts matching the format from normalize_move().

    Raises:
        ConfigurationError: If MOVE_TABLE env var is not set yet.
        RuntimeError:       If google-cloud-bigquery is not installed.
    """
    if not MOVE_TABLE:
        raise _ConfigurationError(
            "GLS_BQ_MOVE_TABLE is not set.\n"
            "Run discover_tables() in a Python shell to find the right table name, then:\n"
            "  export GLS_BQ_MOVE_TABLE=<table_name>   (or add to .env)"
        )

    if not container_ids:
        return []

    unique_ids = list(dict.fromkeys(c.strip() for c in container_ids if c and c.strip()))
    if not unique_ids:
        return []

    dc     = str(int(dc_number)).zfill(5)
    client = _client()

    # Parameterized query — BigQuery handles the IN list via UNNEST
    from google.cloud import bigquery  # noqa: PLC0415

    query = f"""
        SELECT *
        FROM `{DATASET_BYTMS}.{MOVE_TABLE}`
        WHERE CAST(dc_nbr AS STRING) = @dc_nbr
          AND DATE(move_start_ts) BETWEEN @start_date AND @end_date
          AND container_tag_id IN UNNEST(@container_ids)
        ORDER BY move_start_ts DESC
        LIMIT 10000
    """

    job_cfg = bigquery.QueryJobConfig(
        query_parameters=[
            bigquery.ScalarQueryParameter("dc_nbr",        "STRING", dc),
            bigquery.ScalarQueryParameter("start_date",    "DATE",   start_date),
            bigquery.ScalarQueryParameter("end_date",      "DATE",   end_date),
            bigquery.ArrayQueryParameter( "container_ids", "STRING", unique_ids),
        ]
    )

    logger.info(
        "BQ GLS query: DC=%s  %s→%s  ids=%d  table=%s",
        dc, start_date, end_date, len(unique_ids), MOVE_TABLE,
    )

    try:
        rows   = list(client.query(query, job_config=job_cfg).result())
        logger.info("  → %d rows returned", len(rows))
        return [normalize_bq_row(dict(r)) for r in rows]
    except Exception as exc:
        # If the column names don't match, this will show a helpful message
        raise RuntimeError(
            f"BQ query failed — column names may differ from the defaults.\n"
            f"Run discover_tables() to inspect the schema.\nOriginal error: {exc}"
        ) from exc


# ── Normalizer ────────────────────────────────────────────────────────────────
# Column name mapping: BQ column → normalized field name.
# These are educated guesses from Blue Yonder TMS conventions.
# Update after running discover_tables() to see the real column names.

_COL_MAP: dict[str, str] = {
    # move identifier
    "move_id":          "move_id",
    "move_nbr":         "move_id",
    "move_hdr_id":      "move_id",
    # timestamps
    "create_ts":        "creation_date",
    "create_dt":        "creation_date",
    "move_start_ts":    "started_on",
    "start_ts":         "started_on",
    "move_end_ts":      "completed_on",
    "end_ts":           "completed_on",
    "complete_ts":      "completed_on",
    # container
    "container_tag_id": "container_id",
    "cntr_tag_id":      "container_id",
    "extract_id":       "container_id",
    # people / priority
    "priority_cd":      "priority",
    "priority":         "priority",
    "user_id":          "user_id",
    "operator_id":      "user_id",
    # move type + status
    "move_type_cd":     "move_type",
    "move_typ_cd":      "move_type",
    "status_cd":        "status",
    "move_status_cd":   "status",
    # locations
    "from_loc_nbr":     "from_location",
    "from_wh_loc_nbr":  "from_location",
    "to_loc_nbr":       "to_location",
    "to_wh_loc_nbr":    "to_location",
    "whse_area_cd":     "whse_area",
    "sub_ctr_nbr":      "sub_center",
    "batch_nbr":        "batch_number",
    "reporting_loc_nbr":"reporting_loc",
}

_TIMESTAMP_FIELDS = {"creation_date", "started_on", "completed_on"}


def normalize_bq_row(row: dict[str, Any]) -> dict[str, Any]:
    """Map a raw BigQuery row dict to the same format as normalize_move().

    Unknown columns are passed through as-is so nothing is lost.
    """
    out: dict[str, Any] = {
        "move_id":       None,
        "creation_date": None,
        "started_on":    None,
        "completed_on":  None,
        "container_id":  None,
        "priority":      None,
        "user_id":       None,
        "move_type":     None,
        "status":        None,
        "from_location": None,
        "to_location":   None,
        "whse_area":     None,
        "sub_center":    None,
        "batch_number":  None,
        "reporting_loc": None,
        # carry raw BQ row so templates can access any extra columns
        "_raw":          row,
    }

    for col, val in row.items():
        target = _COL_MAP.get(col.lower(), col)
        if target in _TIMESTAMP_FIELDS:
            val = _fmt_ts(val)
        if out.get(target) is None:
            out[target] = val

    return out


def _fmt_ts(val: Any) -> str | None:
    """Normalize BigQuery timestamp / date values to 'YYYY-MM-DD HH:MM'."""
    if val is None:
        return None
    if isinstance(val, datetime):
        return val.strftime("%Y-%m-%d %H:%M")
    if isinstance(val, date):
        return val.strftime("%Y-%m-%d")
    try:
        # epoch-ms integers
        if isinstance(val, (int, float)) and val > 1e10:
            dt = datetime.utcfromtimestamp(val / 1000)
            return dt.strftime("%Y-%m-%d %H:%M")
    except (OSError, OverflowError, ValueError):
        pass
    return str(val)


# ── Helpers ───────────────────────────────────────────────────────────────────

class _ConfigurationError(Exception):
    """Raised when required env vars are not yet set."""


def is_configured() -> bool:
    """Return True if BQ access looks usable (package installed + table set)."""
    try:
        import google.cloud.bigquery  # noqa: F401, PLC0415
        return bool(MOVE_TABLE)
    except ImportError:
        return False
