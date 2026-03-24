"""Standalone script to process RDC Fill Rate CSV without web interface."""
import sys
import os
import json
from services.data_processor import DataProcessor
from pathlib import Path

# Fix Windows encoding for emojis
if sys.platform == 'win32':
    os.system('chcp 65001 >nul 2>&1')
    sys.stdout.reconfigure(encoding='utf-8')


def main():
    """Process CSV file and print results."""
    
    # Default CSV path
    default_csv = r"C:\Users\gsarina\OneDrive - Walmart Inc\Desktop\Fill Rate\Week 7\RDC Fill Rate.csv"
    
    # Get CSV path from command line or use default
    if len(sys.argv) > 1:
        csv_path = sys.argv[1]
    else:
        csv_path = default_csv
    
    print(f"\nRDC Fill Rate Analyzer")
    print(f"Processing: {csv_path}")
    print("=" * 80)
    
    # Check if file exists
    if not Path(csv_path).exists():
        print(f"Error: File not found: {csv_path}")
        print(f"\nUsage: python process_csv.py [path/to/file.csv]")
        sys.exit(1)
    
    # Process the CSV
    processor = DataProcessor()
    
    try:
        df = processor.process_csv_file(csv_path)
        records = processor.process_records(df)
        dashboard = processor.create_dashboard_response(records)
        
        # Print summary
        summary = dashboard.summary
        print(f"\nSUMMARY STATISTICS")
        print("=" * 80)
        print(f"Total Records:           {summary.total_records:,}")
        print(f"Total Misses:            {summary.total_misses:,}")
        print(f"\nSLA MISSES")
        print(f"Unload SLA Drop (>48h):  {summary.unload_sla_drop_count:,}")
        print(f"Unload SLA Live (>4h):   {summary.unload_sla_live_count:,}")
        print(f"Putaway SLA (>8h):       {summary.putaway_sla_miss_count:,}")
        
        if summary.avg_gate_to_receiving_hours:
            print(f"\nTIMING AVERAGES")
            print(f"Avg Gate→Receiving:      {summary.avg_gate_to_receiving_hours:.1f} hours")
        
        if summary.avg_receiving_to_putaway_hours:
            print(f"Avg Receiving→Putaway:   {summary.avg_receiving_to_putaway_hours:.1f} hours")
        
        if summary.avg_putaway_sla_hours_over:
            print(f"Avg Putaway Over SLA:    {summary.avg_putaway_sla_hours_over:.1f} hours")
        
        print(f"\nMISS REASON BREAKDOWN")
        print(f"DC OPS:                  {summary.dc_ops_count:,}")
        print(f"RDC Workload:            {summary.rdc_workload_count:,}")
        if summary.avg_rdc_workload_hours_missed:
            print(f"  → Avg hours missed:    {summary.avg_rdc_workload_hours_missed:.1f} hours")
        print(f"Receipt Timing:          {summary.receipt_timing_count:,}")
        
        # Miss reason breakdown
        print(f"\nDETAILED BREAKDOWN")
        print("=" * 80)
        for breakdown in dashboard.miss_reason_breakdown:
            print(f"{breakdown.reason:40} {breakdown.count:6,} ({breakdown.percentage:5.1f}%)")
        
        # GHD Type breakdown
        print(f"\nGHD TYPE DISTRIBUTION")
        print("=" * 80)
        for ghd_type, count in dashboard.ghd_type_breakdown.items():
            pct = (count / summary.total_records * 100) if summary.total_records > 0 else 0
            print(f"{ghd_type:40} {count:6,} ({pct:5.1f}%)")
        
        # Save detailed results to JSON
        output_file = "rdc_analysis_results.json"
        with open(output_file, 'w') as f:
            json.dump(dashboard.model_dump(), f, indent=2)
        
        print(f"\nComplete analysis saved to: {output_file}")
        print(f"\nTo view in web dashboard, run:")
        print(f"   uvicorn main:app --reload --port 8000")
        print(f"   Then upload the CSV at http://localhost:8000")
        
    except Exception as e:
        print(f"\nError processing CSV: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
