"""Validate Unload SLA Drop hour bucket calculations."""
from services.data_processor import DataProcessor

CSV = r"C:\Users\gsarina\OneDrive - Walmart Inc\Desktop\Fill Rate\Week 7\RDC Fill Rate.csv"
dp = DataProcessor()
with open(CSV, "rb") as f:
    dash = dp.process_csv_to_dashboard(f.read(), miss_sub_reason="UNLOAD SLA DROP")

print("Unload SLA Drop — Hours Over 48-hr Deadline")
print("=" * 52)
total = sum(b.count for b in dash.unload_drop_sla_buckets) or 1
for b in dash.unload_drop_sla_buckets:
    pct = b.count / total * 100
    bar = "#" * int(pct / 2)
    print(f"  {b.label:<14}  {b.count:>5} records  {pct:5.1f}%  {bar}")
print(f"  Total: {total:,} Unload SLA Drop misses")