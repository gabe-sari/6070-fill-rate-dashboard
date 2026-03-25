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
print(f"Avg Putaway Over  : {s.avg_putaway_sla_hours_over} hrs over 8-hr SLA")
print(f"GHD Breakdown     : {dash.ghd_type_breakdown}")

print()
print("=" * 55)
print("DAILY TREND")
print("=" * 55)
for day in dash.daily_trend:
    print(f"  {day.date}  exceptions={day.exception_count:,}  "
          f"OBSL miss units={day.obsl_miss_units:,}")

print()
print("=" * 55)
print("PUTAWAY SLA BUCKETS (hrs over 8-hr deadline)")
print("=" * 55)
for b in dash.putaway_sla_buckets:
    print(f"  {b.label:<12}  count={b.count:,}  "
          f"OBSL miss units={b.obsl_miss_units:,}")