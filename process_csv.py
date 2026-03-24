"""Process one or more RDC Fill Rate CSVs - combines, deduplicates, and analyzes."""
import sys
import os
import json
import pandas as pd
from services.data_processor import DataProcessor
from pathlib import Path

if sys.platform == 'win32':
    os.system('chcp 65001 >nul 2>&1')


DEFAULT_CSV = (
    r"C:\Users\gsarina\OneDrive - Walmart Inc"
    r"\Desktop\Fill Rate\Week 7\RDC Fill Rate.csv"
)

# Columns that together uniquely identify a record
DEDUP_KEYS = [
    "Review Date", "Item Number", "Store Number",
    "Miss Sub Reason", "Receiving Timestamp"
]


def load_and_combine(csv_paths: list[str]) -> pd.DataFrame:
    """Load all CSVs, concatenate, and deduplicate."""
    frames = []
    for path in csv_paths:
        p = Path(path)
        if not p.exists():
            print(f"WARNING: File not found - {path}")
            continue
        df = pd.read_csv(path, low_memory=False)
        print(f"  Loaded {len(df):,} rows from {p.name}")
        frames.append(df)

    if not frames:
        raise FileNotFoundError("No valid CSV files found.")

    combined = pd.concat(frames, ignore_index=True)
    before = len(combined)

    # Deduplicate on key columns that exist in both files
    dedup_cols = [c for c in DEDUP_KEYS if c in combined.columns]
    if dedup_cols:
        combined = combined.drop_duplicates(subset=dedup_cols)

    after = len(combined)
    if before != after:
        print(f"  Deduplicated: {before:,} -> {after:,} rows ({before - after:,} duplicates removed)")

    return combined


def main():
    csv_paths = sys.argv[1:] if len(sys.argv) > 1 else [DEFAULT_CSV]

    print("\nRDC Fill Rate Analyzer")
    print(f"Loading {len(csv_paths)} file(s)...")
    print("=" * 80)

    combined_df = load_and_combine(csv_paths)

    print(f"\nTotal combined records: {len(combined_df):,}")
    print("=" * 80)

    processor = DataProcessor()

    try:
        records = processor.process_records(combined_df)
        dashboard = processor.create_dashboard_response(records)

        summary = dashboard.summary
        print("\nSUMMARY")
        print("=" * 80)
        print(f"Total Exception Records:  {summary.total_misses:,}  (each row = 1 miss event)")
        print(f"Total OBSL Miss Units:    {summary.total_obsl_miss_units:,}  (sum of units missed)")

        print("\nSLA MISSES (record counts)")
        print(f"Unload SLA Drop (>48h):  {summary.unload_sla_drop_count:,}")
        print(f"Unload SLA Live (>4h):   {summary.unload_sla_live_count:,}")
        print(f"Putaway SLA (>8h):       {summary.putaway_sla_miss_count:,}")

        print("\nMISS REASON BREAKDOWN")
        print(f"DC OPS:                  {summary.dc_ops_count:,}")
        print(f"RDC Workload:            {summary.rdc_workload_count:,}")
        if summary.avg_rdc_workload_hours_missed:
            print(f"  -> Avg hours missed:   {summary.avg_rdc_workload_hours_missed:.1f} hrs")
        print(f"Receipt Timing:          {summary.receipt_timing_count:,}")

        print("\nTIMING AVERAGES")
        if summary.avg_gate_to_receiving_hours:
            print(f"Avg Gate->Receiving:     {summary.avg_gate_to_receiving_hours:.1f} hrs")
        if summary.avg_receiving_to_putaway_hours:
            print(f"Avg Receiving->Putaway:  {summary.avg_receiving_to_putaway_hours:.1f} hrs")
        if summary.avg_putaway_sla_hours_over:
            print(f"Avg Putaway Over SLA:    {summary.avg_putaway_sla_hours_over:.1f} hrs")

        print("\nDETAILED BREAKDOWN")
        print("=" * 80)
        for b in dashboard.miss_reason_breakdown:
            print(f"{b.reason:40} {b.count:6,}  ({b.percentage:5.1f}%)")

        print("\nGHD TYPE DISTRIBUTION")
        print("=" * 80)
        for ghd_type, count in dashboard.ghd_type_breakdown.items():
            pct = (count / summary.total_records * 100) if summary.total_records else 0
            print(f"{ghd_type:40} {count:6,}  ({pct:5.1f}%)")

        output_file = "rdc_analysis_results.json"
        with open(output_file, 'w') as f:
            json.dump(dashboard.model_dump(), f, indent=2)
        print(f"\nAnalysis saved to: {output_file}")

    except Exception as e:
        print(f"\nError processing data: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
