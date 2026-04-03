"""Fetch fill-rate data from GDP GraphQL API via operationsMissedCases.

This query returns store-level records (one row per item × store × delivery)
and includes all fields present in the CSV export:
  - Receiving Timestamp, Del Gate In Timestamp, Putaway Timestamp
  - GHD Type CD, Store Number, Delivery Type Code
  - All TTL/SYS/STR/BYR need/order/ship columns
  - Capping, GHD capacity, void, frozen slot, etc.
"""
import argparse
import sys
import json
import warnings
from pathlib import Path

warnings.filterwarnings("ignore")  # suppress httpx SSL noise

import httpx
import pandas as pd

from services.data_processor import DataProcessor

GQL_URL   = "https://api.obsl.walmart.com/obsl/api"
PAGE_SIZE = 10_000

# All fields from OperationsCasesViewDto — matches CSV columns 1-to-1
GQL_QUERY = """
query operationsMissedCases($commonTrendRequest: CommonTrendRequestInput) {
  operationsMissedCases(commonTrendRequest: $commonTrendRequest) {
    datas {
      reviewDate weekStartDate week
      itemNumber itemDesc packType conveyableInd
      channel dcNetwork dcRegion dcType dcNumber storeNbr
      voidCd voidQty
      ttlNeed sysNeed strNeed byrNeed
      ttlReduced ttlOrder sysOrder strOrder byrOrder
      ttlOut sysOut strOut byrOut
      ttlShip ttlInvoiced sysShip strShip byrShip
      obslMiss sentToDc capped
      missGroup missReason missSubReason
      lblDt tloSchedArvlDt mabdDt
      poNumber xrefPoNbr loadId init
      frozenSlotQty cappingDcControllable cappingDcUncontrollable
      ghdTypeCd dcCapacity transmitted
      edfCapping edfCappedWhpkQty addonCasesGhd
      pullForwardQty ghdCapacity trueOuts
      receivingTimestamp delGateInTimestamp putawayTs
      deliveryId deliveryTypeCode receivingNbr
      shipmentJson tupSnapshotTs prelabelledFlag
      originDcNbr originType homeDc originMabdDt
    }
  }
}
"""

# GDP camelCase field → CSV column name (exact match to CSV headers)
COLUMN_MAP = {
    "reviewDate":              "Review Date",
    "weekStartDate":           "Week Start Date",
    "week":                    "Walmart Week",
    "itemNumber":              "Item Number",
    "itemDesc":                "Item Description",
    "packType":                "Pack Type",
    "conveyableInd":           "Conveyable Indicator",
    "channel":                 "Channel",
    "dcNetwork":               "DC Network",
    "dcRegion":                "DC Region",
    "dcType":                  "DC Type",
    "dcNumber":                "DC Number",
    "storeNbr":                "Store Number",
    "voidCd":                  "Void Cd",
    "voidQty":                 "Void Quantity",
    "ttlNeed":                 "TTL Need",
    "sysNeed":                 "SYS Need",
    "strNeed":                 "STR Need",
    "byrNeed":                 "BYR Need",
    "ttlReduced":              "TTL Reduced",
    "ttlOrder":                "TTL Order",
    "sysOrder":                "SYS Order",
    "strOrder":                "STR Order",
    "byrOrder":                "BYR Order",
    "ttlOut":                  "TTL Out",
    "sysOut":                  "SYS Out",
    "strOut":                  "STR Out",
    "byrOut":                  "BYR Out",
    "ttlShip":                 "TTL Ship",
    "ttlInvoiced":             "TTL Invoiced",
    "sysShip":                 "SYS Ship",
    "strShip":                 "STR Ship",
    "byrShip":                 "BYR Ship",
    "obslMiss":                "OBSL Miss",
    "sentToDc":                "Sent To DC",
    "capped":                  "Capped",
    "missGroup":               "Miss Group",
    "missReason":              "Miss Reason",
    "missSubReason":           "Miss Sub Reason",
    "lblDt":                   "Label Date",
    "tloSchedArvlDt":          "TLO Scheduled Arrival Date",
    "mabdDt":                  "MABD Date",
    "poNumber":                "OMS PO Number",
    "xrefPoNbr":               "XREF PO Number",
    "loadId":                  "Load ID",
    "init":                    "Init",
    "frozenSlotQty":           "Frozen Slot Quantity",
    "cappingDcControllable":   "Capping DC Controllable",
    "cappingDcUncontrollable": "Capping DC Uncontrollable",
    "ghdTypeCd":               "GHD Type CD",
    "dcCapacity":              "DC Capacity",
    "transmitted":             "Transmitted",
    "edfCapping":              "EDF Capping",
    "edfCappedWhpkQty":        "EDF Capped Whpk Quantity",
    "addonCasesGhd":           "Addon Cases GHD",
    "pullForwardQty":          "Pull Forward Quantity",
    "ghdCapacity":             "GHD Capacity",
    "trueOuts":                "True Outs",
    "receivingTimestamp":      "Receiving Timestamp",
    "delGateInTimestamp":      "Del Gate In Timestamp",
    "putawayTs":               "Putaway Timestamp",
    "deliveryId":              "Delivery Id",
    "deliveryTypeCode":        "Delivery Type Code",
    "receivingNbr":            "Receiving Number",
    "shipmentJson":            "Shipment JSON",
    "tupSnapshotTs":           "Tup Snapshot Ts",
    "prelabelledFlag":         "Prelabelled Flag",
    "originDcNbr":             "Origin Dc Nbr",
    "originType":              "Origin Type",
    "homeDc":                  "Home Dc",
    "originMabdDt":            "Origin Mabd Dt",
}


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


# Map sub-reasons → parent miss_reason for coarse server-side filtering.
# Sub-reason filtering is intentionally done client-side (pandas) because
# GDP uses slightly different sub-reason label strings across DCs.
_SUB_TO_REASON: dict[str, str] = {
    "PUTAWAY SLA":              "RECEIPT TIMING",
    "UNLOAD SLA DROP":          "RECEIPT TIMING",
    "UNLOAD SLA LIVE":          "RECEIPT TIMING",
    "FROZEN SLOT":              "DC",
    "RDC VOIDS":                "DC",
    "DC OPS":                   "DC",
    "RDC WORKLOAD NOT COMPLETE": "RDC WORKLOAD NOT COMPLETE",
}


def _build_variables(
    start_date: str,
    end_date: str,
    dc_number: int,
    page: int = 1,
    miss_reason: str | None = None,
) -> dict:
    """Build CommonTrendRequestInput variables for operationsMissedCases.

    Only miss_reason is filtered server-side — sub-reason filtering is
    done client-side in pandas so GDP label variations across DCs don't
    cause silent empty results.
    """
    reason_filter = ([{"label": miss_reason, "value": miss_reason}]
                     if miss_reason else [])
    return {
        "commonTrendRequest": {
            "view": "RDC",
            "requestId": "",
            "globalFilter": {
                "reviewDate":     [start_date, end_date],
                "dcNumber":       [{"label": str(dc_number), "value": dc_number}],
                "missGroupMetric":[{"label": "DC Fill Rate", "value": "DC"}],
                "missSubReason":  [],
                "missReason":     reason_filter,
                "missGroup":      [],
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


def fetch_all_pages(
    token: str,
    start_date: str,
    end_date: str,
    dc_number: int,
    miss_sub_reason: str | None = None,
    miss_reason: str | None = None,
) -> list[dict]:
    """Paginate through operationsMissedCases records.

    Pass miss_reason to server-filter the query (coarse filter only).
    Sub-reason is filtered client-side so GDP label variations across
    DCs don't silently drop records.

    When only a sub-reason is supplied (no explicit miss_reason), the
    parent reason is auto-derived from _SUB_TO_REASON so we still send
    a server-side coarse filter and keep the response size manageable.

    Probe data (DC 6070, week 2026-03-14..20):
        RECEIPT TIMING        ~3K rows  (1 page)
        RDC WORKLOAD NOT...   10K+ rows (2+ pages)
        DC (OPS)              ~2K rows  (1 page)
        ALL (no filter)       very large (many pages, ~1-2 min)
    """
    # Derive parent reason from sub-reason when not explicitly provided
    effective_reason = miss_reason
    if miss_sub_reason and not miss_reason:
        effective_reason = _SUB_TO_REASON.get(miss_sub_reason.upper())

    print(f"  [fetch] sub={miss_sub_reason!r}  reason={miss_reason!r}  "
          f"=> effective_reason={effective_reason!r}")

    all_rows: list[dict] = []
    page = 1

    with httpx.Client(verify=False, timeout=60) as client:
        while True:
            print(f"  Fetching page {page} "
                  f"(rows {(page-1)*PAGE_SIZE+1}\u2013{page*PAGE_SIZE})...")
            variables = _build_variables(
                start_date, end_date, dc_number, page,
                miss_reason=effective_reason,
            )
            resp = client.post(
                GQL_URL,
                json={"query": GQL_QUERY, "variables": variables},
                headers=_headers(token),
                timeout=60,
            )

            if resp.status_code == 401:
                raise PermissionError(
                    "GDP SSOTOKEN is expired or invalid (HTTP 401). "
                    "Grab a fresh token from gdp.walmart.com: "
                    "F12 \u2192 Network \u2192 any request \u2192 ssotoken request header."
                )
            if resp.status_code != 200:
                raise ConnectionError(
                    f"GDP API returned HTTP {resp.status_code}: {resp.text[:300]}"
                )

            data = resp.json()
            if data.get("errors"):
                for e in data["errors"][:2]:
                    print(f"  GQL error: {e.get('message', '')[:100]}")
                break

            rows = (
                (data.get("data") or {})
                .get("operationsMissedCases", {})
                .get("datas") or []
            )

            if not rows:
                print(f"  No more rows on page {page}.")
                break

            all_rows.extend(rows)
            print(f"  Got {len(rows):,} rows  |  Total so far: {len(all_rows):,}")

            if len(rows) < PAGE_SIZE:
                break
            page += 1

    return all_rows


def rows_to_dataframe(rows: list[dict]) -> pd.DataFrame:
    """Convert GDP rows to a DataFrame with CSV-matching column names."""
    df = pd.DataFrame(rows)
    df = df.rename(columns={k: v for k, v in COLUMN_MAP.items() if k in df.columns})
    return df


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Fetch from GDP GraphQL API (operationsMissedCases)"
    )
    parser.add_argument("--token", default=None,
                        help="GDP SSOTOKEN (falls back to .env)")
    parser.add_argument("--dc",    default="6070", help="DC Number")
    parser.add_argument("--start", required=True,  help="Start date YYYY-MM-DD")
    parser.add_argument("--end",   required=True,  help="End date YYYY-MM-DD")
    args = parser.parse_args()

    token = (args.token or "").strip()
    if not token:
        from dotenv import dotenv_values
        token = dotenv_values(
            Path(__file__).parent / ".env"
        ).get("SSOTOKEN", "").strip()
    if not token:
        print("ERROR: No SSOTOKEN. Pass --token or set SSOTOKEN in .env")
        sys.exit(1)

    dc_number = int(args.dc)
    print(f"\nGDP GraphQL fetch (operationsMissedCases)")
    print(f"DC {dc_number}  |  {args.start} -> {args.end}")
    print(f"Token: {token[:30]}... ({len(token)} chars)")
    print("=" * 70)

    rows = fetch_all_pages(token, args.start, args.end, dc_number)

    if not rows:
        print("\nERROR: No rows returned. Check SSOTOKEN and date range.")
        sys.exit(1)

    print(f"\nTotal rows fetched: {len(rows):,}")
    df = rows_to_dataframe(rows)

    processor = DataProcessor()
    records   = processor.process_records(df)
    dashboard = processor.create_dashboard_response(records)

    out = Path("rdc_analysis_results.json")
    result = dashboard.model_dump()
    result["data_source"] = "gdp_ops"
    out.write_text(json.dumps(result, indent=2))

    s = dashboard.summary
    print("\nDONE")
    print(f"  Total Exception Records : {s.total_misses:,}")
    print(f"  OBSL Miss Units         : {s.total_obsl_miss_units:,}")
    print(f"  Putaway SLA miss count  : {s.putaway_sla_miss_count:,}")
    print(f"  Unload SLA Drop         : {s.unload_sla_drop_count:,}")
    print(f"  Unload SLA Live         : {s.unload_sla_live_count:,}")
    print(f"  RDC Workload            : {s.rdc_workload_count:,}")
    print(f"  Avg Gate->Receiving hrs : {s.avg_gate_to_receiving_hours}")
    print(f"  Avg Putaway over SLA    : {s.avg_putaway_sla_hours_over}")
    print(f"  Saved: {out}")


if __name__ == "__main__":
    main()
