"""Fetch fill-rate data directly from GDP API and save for report generation."""
import argparse
import sys
import json
import io
from pathlib import Path

import httpx
import pandas as pd

from services.data_processor import DataProcessor

# -----------------------------------------------------------------------
# GDP endpoint catalogue  (we try these in order until one works)
# -----------------------------------------------------------------------
API_BASE       = "https://api.obsl.walmart.com"
DOWNLOAD_PATH  = "/obsl/api/download/downloadStaticDataFile"
TABLE_PATH     = "/obsl/api/tableView"          # JSON table data
ALT_TABLE_PATH = "/obsl/api/v1/tableView"       # alternate version path


def _headers(token: str) -> dict:
    return {
        "authority":       "api.obsl.walmart.com",
        "accept":          "*/*",
        "accept-encoding": "gzip, deflate, br",
        "accept-language": "en-US,en;q=0.9",
        "content-type":    "application/json",
        "origin":          "https://gdp.walmart.com",
        "referer":         "https://gdp.walmart.com/",
        "sectoken":        token,
    }


def _payload(start_date: str, end_date: str, dc_number: int,
             page: int = 1, rows: int = 10_000) -> dict:
    """Build the standard GDP table-view request payload."""
    dc_filter = [{"label": str(dc_number), "value": dc_number}]
    date_range = [start_date, end_date]
    return {
        "view": "RDC",
        "globalFilter": {
            "reviewDate":     date_range,
            "dcNumber":       dc_filter,
            "missGroupMetric": [{"label": "DC Fill Rate", "value": "DC"}],
            "missReason":     [],
            "missSubReason":  [],
            "packType":       [],
            "channel":        [],
            "dcRegion":       [],
            "dcType":         [],
            "network":        [],
        },
        "additionalFilter": {},
        "tableRequest": {
            "sortKey":       "",
            "sortDirection": "ASC",
            "pageNo":        page,
            "rowsPerPage":   rows,
            "searchFilter":  [],
        },
    }


def _download_payload(start_date: str, end_date: str, dc_number: int) -> dict:
    """Payload specifically for the CSV download endpoint."""
    return {
        "view": "RDC",
        "globalFilter": {
            "reviewDate":     [start_date, end_date],
            "dcNumber":       [{"label": str(dc_number), "value": dc_number}],
            "missGroupMetric": [{"label": "DC Fill Rate", "value": "DC"}],
            "missReason":     [],
            "missSubReason":  [],
        },
    }


def _try_csv_download(client: httpx.Client, token: str,
                      start_date: str, end_date: str, dc_number: int) -> bytes | None:
    """Attempt direct CSV download. Returns bytes on success, None on failure."""
    url = API_BASE + DOWNLOAD_PATH
    print(f"  Trying CSV download: {url}")
    try:
        resp = client.post(url,
                           json=_download_payload(start_date, end_date, dc_number),
                           headers=_headers(token),
                           timeout=120)
        print(f"  Status: {resp.status_code}")
        ct = resp.headers.get("content-type", "")
        if resp.status_code == 200 and ("csv" in ct or "octet" in ct or "text" in ct
                                        or len(resp.content) > 1000):
            print(f"  Got {len(resp.content):,} bytes - looks like CSV!")
            return resp.content
        print(f"  Unexpected content-type: {ct!r} — body: {resp.text[:200]}")
    except Exception as e:
        print(f"  Error: {e}")
    return None


def _try_json_table(client: httpx.Client, token: str,
                    start_date: str, end_date: str, dc_number: int) -> list[dict]:
    """Fetch data via JSON table endpoint, paginating until exhausted."""
    all_rows: list[dict] = []
    for path in (TABLE_PATH, ALT_TABLE_PATH):
        url = API_BASE + path
        print(f"  Trying JSON table: {url}")
        try:
            page = 1
            while True:
                payload = _payload(start_date, end_date, dc_number, page=page)
                resp = client.post(url, json=payload,
                                   headers=_headers(token), timeout=60)
                print(f"  Page {page} - Status: {resp.status_code}")
                if resp.status_code != 200:
                    print(f"  Body: {resp.text[:300]}")
                    break

                data = resp.json()

                # GDP typically wraps rows in data.tableData or data.data or data.rows
                rows = (
                    data.get("tableData")
                    or data.get("data")
                    or data.get("rows")
                    or (data if isinstance(data, list) else [])
                )
                if not rows:
                    print(f"  No rows in response - keys: {list(data.keys())[:10]}")
                    break

                all_rows.extend(rows)
                print(f"  Collected {len(all_rows):,} rows so far")

                total = data.get("totalCount") or data.get("total") or 0
                if len(all_rows) >= total or len(rows) == 0:
                    break
                page += 1

            if all_rows:
                return all_rows
        except Exception as e:
            print(f"  Error on {path}: {e}")

    return all_rows


def main():
    parser = argparse.ArgumentParser(description="Fetch data from GDP API")
    parser.add_argument("--token",  required=True, help="GDP SECTOKEN")
    parser.add_argument("--dc",     default="6070", help="DC Number")
    parser.add_argument("--start",  required=True, help="Start date YYYY-MM-DD")
    parser.add_argument("--end",    required=True, help="End date YYYY-MM-DD")
    args = parser.parse_args()

    dc_number = int(args.dc)
    print(f"\nFetching GDP data: DC {dc_number}  |  {args.start} -> {args.end}")
    print("=" * 70)

    with httpx.Client(verify=False) as client:  # Corp proxy handles SSL
        # Strategy 1: Direct CSV download (fastest, matches exact CSV format)
        csv_bytes = _try_csv_download(client, args.token,
                                      args.start, args.end, dc_number)

        if csv_bytes:
            print("\nCSV download successful - processing...")
            df = pd.read_csv(io.BytesIO(csv_bytes), low_memory=False)

        else:
            # Strategy 2: JSON table API (paginated)
            print("\nCSV download failed - trying JSON table API...")
            rows = _try_json_table(client, args.token,
                                   args.start, args.end, dc_number)
            if not rows:
                print("\nERROR: Could not retrieve data from any GDP endpoint.")
                print("Please check:")
                print("  1. Your SECTOKEN is valid (not expired - they last 8 hours)")
                print("  2. You are on Walmart VPN / Eagle WiFi")
                print("  3. You have access to gdp.walmart.com")
                sys.exit(1)

            print(f"\nTotal rows fetched via JSON: {len(rows):,}")
            df = pd.DataFrame(rows)

    print(f"DataFrame: {len(df):,} rows x {len(df.columns)} columns")
    print(f"Columns: {list(df.columns)[:10]}...")

    # Process through standard pipeline
    processor = DataProcessor()
    records   = processor.process_records(df)
    dashboard = processor.create_dashboard_response(records)

    out = Path("rdc_analysis_results.json")
    out.write_text(json.dumps(dashboard.model_dump(), indent=2))

    summary = dashboard.summary
    print(f"\nSUMMARY")
    print(f"  Total Exception Records : {summary.total_misses:,}")
    print(f"  OBSL Miss Units         : {summary.total_obsl_miss_units:,}")
    print(f"  Putaway SLA             : {summary.putaway_sla_miss_count:,}")
    print(f"  Unload SLA Drop         : {summary.unload_sla_drop_count:,}")
    print(f"  Unload SLA Live         : {summary.unload_sla_live_count:,}")
    print(f"\nSaved to: {out}")


if __name__ == "__main__":
    main()
