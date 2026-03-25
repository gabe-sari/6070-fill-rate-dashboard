"""Compare CSV vs GDP data for Putaway SLA misses."""
import sys
import warnings
import json
import pandas as pd
warnings.filterwarnings("ignore")

CSV_PATH = r"C:\Users\gsarina\OneDrive - Walmart Inc\Desktop\Fill Rate\Week 7\Putaway SLA.csv"

# ── 1. Analyze the CSV ──────────────────────────────────────────────────────────
print("=" * 70)
print("CSV ANALYSIS")
print("=" * 70)

df = pd.read_csv(CSV_PATH)
print(f"Total rows          : {len(df):,}")
print(f"Columns             : {list(df.columns)[:10]} ...")
print(f"Review Date range   : {df['Review Date'].min()} to {df['Review Date'].max()}")
print(f"Unique items        : {df['Item Number'].nunique():,}")
print(f"Unique stores       : {df['Store Number'].nunique():,}")
print(f"Miss Sub Reasons    : {df['Miss Sub Reason'].unique().tolist()}")
print(f"Miss Reasons        : {df['Miss Reason'].unique().tolist()}")
print(f"GHD Type values     : {df['GHD Type CD'].unique().tolist()}")
print(f"Sum OBSL Miss       : {df['OBSL Miss'].sum():,.0f}")
print()

# Breakdown by review date
print("Rows per Review Date:")
for date, cnt in df.groupby('Review Date').size().items():
    miss_sum = df[df['Review Date']==date]['OBSL Miss'].sum()
    print(f"  {date}  -> {cnt:,} rows  |  OBSL Miss sum: {miss_sum:,.0f}")

print()
print("Top 10 items by OBSL Miss sum:")
top = df.groupby(['Item Number','Item Description'])['OBSL Miss'].sum().sort_values(ascending=False).head(10)
for (item, desc), total in top.items():
    stores = df[df['Item Number']==item]['Store Number'].nunique()
    print(f"  {item}  {desc[:30]:<30}  miss={total:,.0f}  stores={stores}")

print()

# Key: what is the 'OBSL Miss' column? Is it cases per store?
print("OBSL Miss column sample values:")
print(df['OBSL Miss'].value_counts().head(10).to_string())
print(f"Mean OBSL Miss per row: {df['OBSL Miss'].mean():.2f}")

# Receiving timestamps
if 'Receiving Timestamp' in df.columns:
    df['Receiving Timestamp'] = pd.to_datetime(df['Receiving Timestamp'], errors='coerce')
    df['Putaway Timestamp']   = pd.to_datetime(df['Putaway Timestamp'],   errors='coerce')
    df['Del Gate In Timestamp'] = pd.to_datetime(df['Del Gate In Timestamp'], errors='coerce')
    df['putaway_hours'] = (df['Putaway Timestamp'] - df['Receiving Timestamp']).dt.total_seconds() / 3600
    over_sla = df[df['putaway_hours'] > 8]
    print(f"\nRows with putaway > 8h from Receiving: {len(over_sla):,}")
    print(f"Avg hours over 8h SLA: {(over_sla['putaway_hours'] - 8).mean():.2f}")

print()
print("=" * 70)
print("GDP DATA (from saved rdc_analysis_results.json if available)")
print("=" * 70)

import httpx
from pathlib import Path
from dotenv import dotenv_values

token = dotenv_values(Path(__file__).parent / ".env")["SSOTOKEN"]
headers = {"authority": "api.obsl.walmart.com", "accept": "*/*",
           "content-type": "application/json", "origin": "https://gdp.walmart.com",
           "referer": "https://gdp.walmart.com/", "ssotoken": token}

# Fetch all pages for Putaway SLA sub-reason only
GQL = """
query itemMissedCases($commonTrendRequest: CommonTrendRequestInput) {
  itemMissedCases(commonTrendRequest: $commonTrendRequest) {
    datas {
      reviewDate itemNumber itemDesc dcNumber
      missGroup missReason missSubReason missedCases poNumber
    }
  }
}
"""

def fetch_page(page, miss_sub_reason_filter=None):
    f = {
        "commonTrendRequest": {
            "view": "RDC", "requestId": "",
            "globalFilter": {
                "reviewDate":     ["2026-03-14", "2026-03-20"],
                "dcNumber":       [{"label": "6070", "value": 6070}],
                "missGroupMetric":[{"label": "DC Fill Rate", "value": "DC"}],
                "missSubReason":  [{"label": miss_sub_reason_filter, "value": miss_sub_reason_filter}] if miss_sub_reason_filter else [],
                "missReason": [], "missGroup": [], "packType": [],
                "channel": [], "network": [], "dcRegion": [], "dcType": [],
            },
            "tableRequest": {"pageNo": page, "rowsPerPage": 10000,
                             "sortKey": "", "sortDirection": "ASC", "searchFilter": []},
        }
    }
    r = httpx.post("https://api.obsl.walmart.com/obsl/api",
                   json={"query": GQL, "variables": f}, headers=headers,
                   verify=False, timeout=60)
    return (r.json().get("data") or {}).get("itemMissedCases", {}).get("datas") or []

# First fetch without any sub-reason filter to see all data
print("\nFetching ALL items (no sub-reason filter)...")
all_rows = []
for pg in range(1, 20):
    rows = fetch_page(pg)
    all_rows.extend(rows)
    print(f"  Page {pg}: {len(rows)} rows (total {len(all_rows)})")
    if len(rows) < 10000:
        break

gdp_df = pd.DataFrame(all_rows)
if not gdp_df.empty:
    print(f"\nGDP Total rows (unfiltered): {len(gdp_df):,}")
    print(f"GDP missSubReason values:\n{gdp_df['missSubReason'].value_counts().to_string()}")
    print(f"\nGDP Sum missedCases: {gdp_df['missedCases'].sum():,}")
    putaway_gdp = gdp_df[gdp_df['missSubReason'].str.upper().str.contains('PUTAWAY', na=False)]
    print(f"GDP Putaway SLA rows (client-filtered): {len(putaway_gdp):,}")
    print(f"GDP Putaway SLA missedCases sum: {putaway_gdp['missedCases'].sum():,}")
    print(f"GDP Putaway unique items: {putaway_gdp['itemNumber'].nunique():,}")
    print(f"GDP Review dates for Putaway: {sorted(putaway_gdp['reviewDate'].unique())}")

    # Save for inspection
    gdp_df.to_csv("gdp_vs_csv_compare.csv", index=False)
    print("\nSaved full GDP data to gdp_vs_csv_compare.csv")
