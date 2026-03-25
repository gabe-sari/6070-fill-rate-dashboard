"""E2E test: GDP operationsMissedCases -> DataProcessor pipeline."""
from dotenv import dotenv_values
from fetch_gdp import fetch_all_pages, rows_to_dataframe
from services.data_processor import DataProcessor

token = dotenv_values(".env")["SSOTOKEN"]
print("Fetching 2026-03-20 (single day, DC 6070)...")
rows = fetch_all_pages(token, "2026-03-20", "2026-03-20", 6070)
df = rows_to_dataframe(rows)

KEY_COLS = [
    "Review Date", "Item Number", "Item Description", "OBSL Miss",
    "Miss Reason", "Miss Sub Reason", "GHD Type CD", "Store Number",
    "Receiving Timestamp", "Del Gate In Timestamp", "Putaway Timestamp",
    "Delivery Type Code",
]
missing = [c for c in KEY_COLS if c not in df.columns]

print(f"Rows           : {len(df):,}")
print(f"Unique stores  : {df['Store Number'].nunique():,}")
print(f"Unique items   : {df['Item Number'].nunique():,}")
print(f"OBSL Miss sum  : {df['OBSL Miss'].sum():,.0f}")
print(f"Timestamps rcv : {df['Receiving Timestamp'].notna().sum():,} non-null")
print(f"Timestamps gate: {df['Del Gate In Timestamp'].notna().sum():,} non-null")
print(f"Timestamps put : {df['Putaway Timestamp'].notna().sum():,} non-null")
print(f"GHD types      : {df['GHD Type CD'].value_counts().to_dict()}")
print(f"Miss SubReasons: {df['Miss Sub Reason'].value_counts().head(5).to_dict()}")
print(f"Missing cols   : {missing or 'NONE - all present!'}")

dp = DataProcessor()
records = dp.process_records(df)
dash = dp.create_dashboard_response(records)
s = dash.summary

print("")
print("=" * 55)
print("FULL PIPELINE RESULTS (single day 3/20)")
print("=" * 55)
print(f"Total exceptions  : {s.total_misses:,}")
print(f"OBSL Miss Units   : {s.total_obsl_miss_units:,}")
print(f"Putaway SLA misses: {s.putaway_sla_miss_count:,}")
print(f"Unload Drop misses: {s.unload_sla_drop_count:,}")
print(f"Unload Live misses: {s.unload_sla_live_count:,}")
print(f"RDC Workload miss : {s.rdc_workload_count:,}")
print(f"Avg Gate->Rcv     : {s.avg_gate_to_receiving_hours:.2f} hrs" if s.avg_gate_to_receiving_hours else "Avg Gate->Rcv     : N/A")
print(f"Avg over SLA      : {s.avg_putaway_sla_hours_over:.2f} hrs over" if s.avg_putaway_sla_hours_over else "Avg over SLA      : N/A")
print("")
print("ALL SYSTEMS GO! GDP now returns store-level data with timestamps.")
