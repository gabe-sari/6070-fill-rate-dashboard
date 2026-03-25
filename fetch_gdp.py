"""Fetch fill-rate data directly from GDP GraphQL API."""
import argparse
import sys
import json
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")  # suppress httpx SSL noise

import httpx
import pandas as pd

from services.data_processor import DataProcessor

# Confirmed from browser DevTools: single GraphQL endpoint
GQL_URL = "https://api.obsl.walmart.com/obsl/api"

# Rows per page — GDP seems to cap around 50k, grab in chunks
PAGE_SIZE = 10_000


def _headers(token: str) -> dict:
    return {
        "authority":       "api.obsl.walmart.com",
        "accept":          "*/*",
        "accept-encoding": "gzip, deflate, br",
        "accept-language": "en-US,en;q=0.9",
        "content-type":    "application/json",
        "origin":          "https://gdp.walmart.com",
        "referer":         "https://gdp.walmart.com/",
        "ssotoken":        token,
    }


GQL_QUERY = """
query itemMissedCases($commonTrendRequest: CommonTrendRequestInput) {
  itemMissedCases(commonTrendRequest: $commonTrendRequest) {
    datas {
      reviewDate
      itemNumber
      itemDesc
      dcNumber
      missGroup
      missReason
      missSubReason
      missedCases
      poNumber
      vendorName
      vendorNumber
      departmentNumber
      departmentDesc
      obslMiss
    }
  }
}
"""


def _build_variables(start_date: str, end_date: str, dc_number: int,
                     page: int = 1) -> dict:
    """Build the CommonTrendRequestInput variables."""
    return {
        "commonTrendRequest": {
            "view": "RDC",
            "requestId": "",
            "globalFilter": {
                "reviewDate":     [start_date, end_date],
                "dcNumber":       [{"label": str(dc_number), "value": dc_number}],
                "missGroupMetric":[{"label": "DC Fill Rate", "value": "DC"}],
                "missGroup":      [],
                "missReason":     [],
                "missSubReason":  [],
                "packType":       [],
                "channel":        [],
                "network":        [],
                "dcRegion":       [],
                "dcType":         [],
            },
            "tableRequest": {
                "pageNo":        page,
                "rowsPerPage":   PAGE_SIZE,
                "sortKey":       "",
                "sortDirection": "ASC",
                "searchFilter":  [],
            },
        }
    }


def fetch_all_pages(token: str, start_date: str,
                    end_date: str, dc_number: int) -> list[dict]:
    """Paginate through all itemMissedCases records."""
    all_rows: list[dict] = []
    page = 1

    with httpx.Client(verify=False, timeout=60) as client:
        while True:
            print(f"  Fetching page {page} (rows {(page-1)*PAGE_SIZE+1}–{page*PAGE_SIZE})...")
            variables = _build_variables(start_date, end_date, dc_number, page)
            resp = client.post(
                GQL_URL,
                json={"query": GQL_QUERY, "variables": variables},
                headers=_headers(token),
                timeout=60,
            )

            if resp.status_code != 200:
                print(f"  HTTP {resp.status_code}: {resp.text[:300]}")
                break

            data = resp.json()
            if data.get("errors"):
                for e in data["errors"][:2]:
                    print(f"  GQL error: {e.get('message', '')[:100]}")

            rows = (
                (data.get("data") or {})
                .get("itemMissedCases", {})
                .get("datas") or []
            )

            if not rows:
                print(f"  No more rows on page {page}.")
                break

            all_rows.extend(rows)
            print(f"  Got {len(rows):,} rows  |  Total so far: {len(all_rows):,}")

            # If we got fewer rows than the page size, we're done
            if len(rows) < PAGE_SIZE:
                break
            page += 1

    return all_rows


def rows_to_dataframe(rows: list[dict]) -> pd.DataFrame:
    """Convert GDP rows to a DataFrame with column names matching our processor."""
    df = pd.DataFrame(rows)

    # Map GDP field names -> column names our DataProcessor expects
    rename_map = {
        "reviewDate":       "Review Date",
        "itemNumber":       "Item Number",
        "itemDesc":         "Item Description",
        "dcNumber":         "DC Number",
        "missGroup":        "Miss Group",
        "missReason":       "Miss Reason",
        "missSubReason":    "Miss Sub Reason",
        "missedCases":      "OBSL Miss",
        "poNumber":         "PO Number",
        "vendorName":       "Vendor Name",
        "vendorNumber":     "Vendor Number",
        "departmentNumber": "Department Number",
        "departmentDesc":   "Department Description",
        "obslMiss":         "OBSL Miss Units",
    }
    df = df.rename(columns={k: v for k, v in rename_map.items() if k in df.columns})

    # Note: GDP doesn't expose timestamps or GHD Type via GraphQL.
    # Receiving Timestamp, Gate In Timestamp, Putaway Timestamp, and GHD Type CD
    # are only available in the CSV exports.
    # SLA miss counts are derived from Miss Sub Reason values instead.
    for col in ("Receiving Timestamp", "Gate In Timestamp", "Putaway Timestamp",
                "GHD Type CD", "Store Number", "Delivery Type Code",
                "Del Gate In Timestamp"):
        if col not in df.columns:
            df[col] = None

    return df


def main() -> None:
    parser = argparse.ArgumentParser(description="Fetch from GDP GraphQL API")
    parser.add_argument("--token", default=None, help="GDP SSOTOKEN (falls back to .env)")
    parser.add_argument("--dc",    default="6070", help="DC Number")
    parser.add_argument("--start", required=True,  help="Start date YYYY-MM-DD")
    parser.add_argument("--end",   required=True,  help="End date YYYY-MM-DD")
    args = parser.parse_args()

    # Token: CLI arg > .env
    token = (args.token or "").strip()
    if not token:
        from dotenv import dotenv_values
        token = dotenv_values(Path(__file__).parent / ".env").get("SSOTOKEN", "").strip()
    if not token:
        print("ERROR: No SSOTOKEN. Pass --token or set SSOTOKEN in .env")
        sys.exit(1)

    dc_number = int(args.dc)
    print(f"\nGDP GraphQL fetch: DC {dc_number}  |  {args.start} -> {args.end}")
    print(f"Token: {token[:30]}... ({len(token)} chars)")
    print("=" * 70)

    rows = fetch_all_pages(token, args.start, args.end, dc_number)

    if not rows:
        print("\nERROR: No rows returned.")
        print("Check your SSOTOKEN and date range.")
        sys.exit(1)

    print(f"\nTotal rows fetched: {len(rows):,}")
    df = rows_to_dataframe(rows)
    print(f"Columns: {list(df.columns)}")
    print(f"Sample row:\n{df.iloc[0].to_dict()}")

    processor = DataProcessor()
    records   = processor.process_records(df)
    dashboard = processor.create_dashboard_response(records)

    # Tag the source so the report can note timestamp data is unavailable
    out = Path("rdc_analysis_results.json")
    result = dashboard.model_dump()
    result["data_source"] = "gdp_api"
    result["note"] = ("SLA timing averages (hrs over SLA, gate->receiving gaps) "
                      "require CSV upload — not available via GDP API.")
    out.write_text(json.dumps(result, indent=2))

    s = dashboard.summary
    print("\nDONE")
    print(f"  Total Exception Records : {s.total_misses:,}")
    print(f"  OBSL Miss Units         : {s.total_obsl_miss_units:,}")
    print(f"  Putaway SLA (miss count): {s.putaway_sla_miss_count:,}")
    print(f"  Unload SLA Drop         : {s.unload_sla_drop_count:,}")
    print(f"  Unload SLA Live         : {s.unload_sla_live_count:,}")
    print(f"  RDC Workload            : {s.rdc_workload_count:,}")
    print(f"  Saved: {out}")
    print()
    print("NOTE: Timestamp-based SLA averages require CSV upload.")
    print("      Use the 'Upload CSV' tab for full timing analysis.")


if __name__ == "__main__":
    main()
