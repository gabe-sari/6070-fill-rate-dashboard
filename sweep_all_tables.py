"""
Comprehensive BigQuery Table Sweep - Find ALL OBSL tables with timestamp data.
"""
import os
from dotenv import load_dotenv
from google.cloud import bigquery
from google.auth import default

load_dotenv()

billing_project = os.getenv("BQ_BILLING_PROJECT", "wmt-wmsc-dceng")
credentials, _ = default(quota_project_id=billing_project)
client = bigquery.Client(credentials=credentials, project=billing_project)

print("=" * 100)
print(" " * 30 + "BIGQUERY TABLE SWEEP")
print("=" * 100)
print("\nSearching project: wmt-supply-chain-obsl")
print("Looking for: Tables with timestamp/delivery data for 2026\n")

try:
    # List all datasets
    datasets = list(client.list_datasets("wmt-supply-chain-obsl"))
    
    print(f"Found {len(datasets)} datasets\n")
    print("=" * 100)
    
    all_tables = []
    timestamp_tables = []
    
    for dataset in datasets:
        dataset_id = dataset.dataset_id
        print(f"\n[DATASET: {dataset_id}]")
        
        try:
            # List all tables in dataset
            tables = list(client.list_tables(f"wmt-supply-chain-obsl.{dataset_id}"))
            
            print(f"  Tables: {len(tables)}")
            
            for table in tables:
                full_table_id = f"wmt-supply-chain-obsl.{dataset_id}.{table.table_id}"
                
                try:
                    # Get table metadata
                    table_ref = client.get_table(full_table_id)
                    row_count = table_ref.num_rows if table_ref.num_rows else 0
                    
                    # Collect info
                    table_info = {
                        'dataset': dataset_id,
                        'table': table.table_id,
                        'full_id': full_table_id,
                        'rows': row_count,
                        'columns': len(table_ref.schema),
                        'schema': table_ref.schema
                    }
                    all_tables.append(table_info)
                    
                    # Check for timestamp columns
                    timestamp_cols = [
                        f.name for f in table_ref.schema 
                        if any(keyword in f.name.lower() for keyword in [
                            'timestamp', 'time', 'ts', 'date', 'tup', 
                            'receiving', 'gate', 'putaway', 'delivery'
                        ])
                    ]
                    
                    if timestamp_cols:
                        table_info['timestamp_cols'] = timestamp_cols
                        timestamp_tables.append(table_info)
                        print(f"    ✓ {table.table_id:50s} ({row_count:>12,} rows, {len(timestamp_cols)} time cols)")
                    else:
                        print(f"      {table.table_id:50s} ({row_count:>12,} rows)")
                    
                except Exception as e:
                    print(f"      {table.table_id:50s} [ERROR: {str(e)[:50]}]")
                    
        except Exception as e:
            print(f"  ERROR accessing dataset: {e}")
    
    # Print summary
    print("\n" + "=" * 100)
    print(" " * 35 + "SUMMARY")
    print("=" * 100)
    
    print(f"\nTotal tables found: {len(all_tables)}")
    print(f"Tables with timestamp columns: {len(timestamp_tables)}")
    
    # Show tables with timestamps
    if timestamp_tables:
        print("\n" + "=" * 100)
        print("TABLES WITH TIMESTAMP COLUMNS (Potential Candidates)")
        print("=" * 100)
        
        for i, t in enumerate(timestamp_tables, 1):
            print(f"\n{i}. {t['full_id']}")
            print(f"   Rows: {t['rows']:,}")
            print(f"   Timestamp columns ({len(t['timestamp_cols'])}):")
            for col in t['timestamp_cols'][:10]:  # Show first 10
                print(f"     - {col}")
            if len(t['timestamp_cols']) > 10:
                print(f"     ... and {len(t['timestamp_cols']) - 10} more")
    
    # Now check which ones have 2026 data
    print("\n" + "=" * 100)
    print("CHECKING FOR 2026 DATA IN TIMESTAMP TABLES")
    print("=" * 100)
    
    candidates_with_2026 = []
    
    for t in timestamp_tables:
        print(f"\nChecking: {t['table']}")
        
        # Find a date column to check
        date_cols = [
            f.name for f in t['schema']
            if f.field_type == 'DATE' and any(kw in f.name.lower() for kw in ['date', 'review', 'day'])
        ]
        
        if date_cols:
            date_col = date_cols[0]
            
            # Try to get date range
            try:
                query = f"""
                SELECT 
                    MIN({date_col}) as min_date,
                    MAX({date_col}) as max_date,
                    COUNT(*) as total_rows
                FROM `{t['full_id']}`
                """
                
                result = client.query(query).result()
                row = next(result)
                
                print(f"  Date column: {date_col}")
                print(f"  Date range: {row.min_date} to {row.max_date}")
                print(f"  Total rows: {row.total_rows:,}")
                
                # Check if has 2026 data
                if row.max_date and row.max_date.year >= 2026:
                    print(f"  ✓✓✓ HAS 2026 DATA! ✓✓✓")
                    
                    # Check specifically for DC 6070
                    dc_cols = [f.name for f in t['schema'] if 'dc' in f.name.lower() or 'whse' in f.name.lower()]
                    if dc_cols:
                        dc_col = dc_cols[0]
                        query_6070 = f"""
                        SELECT COUNT(*) as count
                        FROM `{t['full_id']}`
                        WHERE {dc_col} = 6070
                          AND {date_col} >= '2026-05-01'
                          AND {date_col} <= '2026-05-13'
                        """
                        result_6070 = client.query(query_6070).result()
                        row_6070 = next(result_6070)
                        
                        if row_6070.count > 0:
                            print(f"  ✓✓✓ HAS DC 6070 DATA FOR MAY 2026: {row_6070.count:,} rows! ✓✓✓")
                            candidates_with_2026.append({
                                **t,
                                'dc_6070_may_2026': row_6070.count,
                                'date_range': f"{row.min_date} to {row.max_date}"
                            })
                    else:
                        candidates_with_2026.append({
                            **t,
                            'date_range': f"{row.min_date} to {row.max_date}"
                        })
                        
            except Exception as e:
                print(f"  ERROR checking dates: {str(e)[:100]}")
        else:
            print(f"  No date column found to check")
    
    # Final recommendations
    if candidates_with_2026:
        print("\n" + "=" * 100)
        print(" " * 25 + "🎯 RECOMMENDED TABLES TO USE 🎯")
        print("=" * 100)
        
        for i, c in enumerate(candidates_with_2026, 1):
            print(f"\n{i}. {c['full_id']}")
            print(f"   Date Range: {c['date_range']}")
            if 'dc_6070_may_2026' in c:
                print(f"   DC 6070 (May 2026): {c['dc_6070_may_2026']:,} records")
            print(f"   Timestamp Columns: {', '.join(c['timestamp_cols'][:5])}")
            if len(c['timestamp_cols']) > 5:
                print(f"                      ... and {len(c['timestamp_cols']) - 5} more")
    else:
        print("\n[WARNING] No tables found with 2026 data AND timestamp columns")
        print("This explains why we can't get the full GDP feature set")
    
    print("\n" + "=" * 100)
    print("SWEEP COMPLETE")
    print("=" * 100)

except Exception as e:
    print(f"\n[ERROR] Failed to access BigQuery: {e}")
    import traceback
    traceback.print_exc()
