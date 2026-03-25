"""Validate TUP timing calculations against the full RDC Fill Rate CSV."""
from services.data_processor import DataProcessor
import sys
sys.stdout.reconfigure(encoding='utf-8')

CSV = r"C:\Users\gsarina\OneDrive - Walmart Inc\Desktop\Fill Rate\Week 7\RDC Fill Rate.csv"
dp = DataProcessor()
with open(CSV, "rb") as f:
    dash = dp.process_csv_to_dashboard(
        f.read(),
        miss_sub_reason="UNLOAD SLA DROP"
    )

s = dash.summary
total = s.total_records or 1

print("=" * 60)
print("TUP ANALYSIS -- Unload SLA Drop (48-hr SLA)")
print("=" * 60)
print(f"Total Unload SLA Drop records : {s.total_records:,}")
print()
print("Accountability breakdown:")
print(f"  [WITHIN] TUP declared within 48h : {s.tup_flagged_within_sla:,}"
      f" ({s.tup_flagged_within_sla/total*100:.1f}%)"
      f" -> DC knew, still missed")
print(f"  [LATE]   TUP declared after  48h : {s.tup_flagged_after_sla:,}"
      f" ({s.tup_flagged_after_sla/total*100:.1f}%)"
      f" -> Flagged too late")
print(f"  [NONE]   No TUP at all           : {s.tup_not_flagged:,}"
      f" ({s.tup_not_flagged/total*100:.1f}%)"
      f" -> System/HO gap")
print()
if s.avg_gate_to_tup_hours is not None:
    print(f"Avg Gate-In -> TUP declared : {s.avg_gate_to_tup_hours:.1f} hrs")
if s.avg_tup_to_received_hours is not None:
    print(f"Avg TUP declared -> Received: {s.avg_tup_to_received_hours:.1f} hrs")
print()
print("Sample records (first 5 Unload SLA Drop):")
for r in dash.records[:5]:
    g2t = f"{r.gate_to_tup_hours:.1f}h" if r.gate_to_tup_hours is not None else "None"
    t2r = f"{r.tup_to_received_hours:.1f}h" if r.tup_to_received_hours is not None else "None"
    print(f"  Item {r.item_number}  gate->tup={g2t}  tup->rcv={t2r}  "
          f"within_sla={r.tup_declared_within_sla}  tup_ts={r.tup_snapshot_ts}")