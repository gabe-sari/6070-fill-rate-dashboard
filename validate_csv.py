"""Quick validation: process the Putaway SLA CSV through the full pipeline."""
from services.data_processor import DataProcessor

CSV = r"C:\Users\gsarina\OneDrive - Walmart Inc\Desktop\Fill Rate\Week 7\Putaway SLA.csv"
dp = DataProcessor()
with open(CSV, "rb") as f:
    dash = dp.process_csv_to_dashboard(f.read())

s = dash.summary
print("=" * 55)
print("CSV UPLOAD PIPELINE RESULTS")
print("=" * 55)
print(f"Total Exceptions  : {s.total_records:,}")
print(f"OBSL Miss Units   : {s.total_obsl_miss_units:,}")
print(f"Putaway SLA Misses: {s.putaway_sla_miss_count:,}")
print(f"Unload Drop       : {s.unload_sla_drop_count:,}")
print(f"Unload Live       : {s.unload_sla_live_count:,}")
print(f"Avg Gate->Rcv hrs : {s.avg_gate_to_receiving_hours}")
print(f"Avg Rcv->Putaway  : {s.avg_receiving_to_putaway_hours}")
print(f"Avg Putaway Over  : {s.avg_putaway_sla_hours_over} hrs over 8-hr SLA")
print(f"GHD Breakdown     : {dash.ghd_type_breakdown}")
for m in dash.miss_reason_breakdown:
    print(f"  {m.reason}: {m.count}")
