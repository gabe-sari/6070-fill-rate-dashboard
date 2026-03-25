"""Test operationsMissedCases query - the store-level GDP endpoint."""
import json, httpx, warnings, pandas as pd
warnings.filterwarnings("ignore")
from pathlib import Path
from dotenv import dotenv_values

token = dotenv_values(Path(__file__).parent / ".env")["SSOTOKEN"]
headers = {
    "authority": "api.obsl.walmart.com", "accept": "*/*",
    "content-type": "application/json",
    "origin": "https://gdp.walmart.com",
    "referer": "https://gdp.walmart.com/",
    "ssotoken": token,
}

# Every field from OperationsCasesViewDto mapped to its CSV column name
OPS_QUERY = """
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

def fetch_ops_page(page, miss_sub_reason=None):
    sub_filter = [{"label": miss_sub_reason, "value": miss_sub_reason}] if miss_sub_reason else []
    variables = {
        "commonTrendRequest": {
            "view": "RDC", "requestId": "",
            "globalFilter": {
                "reviewDate":      ["2026-03-14", "2026-03-20"],
                "dcNumber":        [{"label": "6070", "value": 6070}],
                "missGroupMetric": [{"label": "DC Fill Rate", "value": "DC"}],
                "missSubReason":   sub_filter,
                "missReason": [], "missGroup": [], "packType": [],
                "channel": [], "network": [], "dcRegion": [], "dcType": [],
            },
            "tableRequest": {
                "pageNo": page, "rowsPerPage": 10000,
                "sortKey": "", "sortDirection": "ASC", "searchFilter": [],
            },
        }
    }
    r = httpx.post("https://api.obsl.walmart.com/obsl/api",
                   json={"query": OPS_QUERY, "variables": variables},
                   headers=headers, verify=False, timeout=60)
    resp = r.json()
    if resp.get("errors"):
        print("GQL ERROR:", resp["errors"][0]["message"][:300])
        return []
    return (resp.get("data") or {}).get("operationsMissedCases", {}).get("datas") or []

print("=" * 65)
print("TEST: operationsMissedCases - PUTAWAY SLA filter, week 3/14-3/20")
print("=" * 65)
all_rows = []
for pg in range(1, 30):
    rows = fetch_ops_page(pg, miss_sub_reason="PUTAWAY SLA")
    all_rows.extend(rows)
    print(f"  Page {pg}: {len(rows)} rows  (total so far: {len(all_rows)})")
    if len(rows) < 10000:
        break

if not all_rows:
    print("No rows returned - trying without sub-reason filter...")
    for pg in range(1, 5):
        rows = fetch_ops_page(pg)
        all_rows.extend(rows)
        print(f"  Page {pg} (unfiltered): {len(rows)} rows")
        if len(rows) < 10000:
            break

if all_rows:
    df = pd.DataFrame(all_rows)
    print(f"\n{'='*65}")
    print(f"RESULTS")
    print(f"{'='*65}")
    print(f"Total rows        : {len(df):,}")
    print(f"Unique items      : {df['itemNumber'].nunique():,}")
    print(f"Unique stores     : {df['storeNbr'].nunique() if 'storeNbr' in df.columns else 'N/A'}")
    print(f"OBSL Miss sum     : {df['obslMiss'].sum():,.0f}" if 'obslMiss' in df.columns else '')
    print(f"Has receivingTs   : {'receivingTimestamp' in df.columns and df['receivingTimestamp'].notna().any()}")
    print(f"Has gateIn        : {'delGateInTimestamp' in df.columns and df['delGateInTimestamp'].notna().any()}")
    print(f"Has putawayTs     : {'putawayTs' in df.columns and df['putawayTs'].notna().any()}")
    print(f"Has ghdTypeCd     : {'ghdTypeCd' in df.columns and df['ghdTypeCd'].notna().any()}")
    print(f"storeNbr sample   : {df['storeNbr'].head(5).tolist() if 'storeNbr' in df.columns else 'N/A'}")
    print(f"missSubReason vals: {df['missSubReason'].value_counts().head(5).to_dict() if 'missSubReason' in df.columns else 'N/A'}")
    print(f"ghdTypeCd vals    : {df['ghdTypeCd'].value_counts().to_dict() if 'ghdTypeCd' in df.columns else 'N/A'}")
    print(f"reviewDate range  : {df['reviewDate'].min()} -> {df['reviewDate'].max()}")
    print(f"\nSample row:")
    print(json.dumps(all_rows[0], indent=2))
    # Compare to CSV expected: 2066 rows, 4165 OBSL miss, 96 items, 239 stores
    print(f"\n--- vs CSV ---")
    print(f"CSV: 2,066 rows | 96 items | 239 stores | 4,165 OBSL miss")
    print(f"GDP: {len(df):,} rows | {df['itemNumber'].nunique():,} items | "
          f"{df['storeNbr'].nunique() if 'storeNbr' in df.columns else '?'} stores | "
          f"{df['obslMiss'].sum():,.0f} OBSL miss" if 'obslMiss' in df.columns else '')
