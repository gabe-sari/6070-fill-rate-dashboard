"""Quick targeted search for the main OBSL tables with 2026 data."""
import os
from dotenv import load_dotenv
from google.cloud import bigquery
from google.auth import default

load_dotenv()

billing_project = os.getenv("BQ_BILLING_PROJECT", "wmt-wmsc-dceng")
credentials, _ = default(quota_project_id=billing_project)
client = bigquery.Client(credentials=credentials, project=billing_project)

print("=" * 100)
print("TARGETED TABLE SEARCH - Looking for main OBSL tables with 2026 timestamp data")
print("=" * 100)

# Target specific datasets that are most likely to have production data
target_datasets = [
    "us_supplychain_obsl_tables",          # Main production RCA data
    "us_supplychain_obsl_it_tables",       # IT/integration tables (has obsl_po_data)
    "qa_us_supplychain_obsl_it_tables",    # QA tables
]

# Target specific table patterns
target_patterns = [
    "obsl_po",
    "obsl_rca", 
    "rca_data",
    "po_data",
    "delivery",
    "receiving",
    "timestamp",
]

candidates = []

for dataset_id in target_datasets:
    print(f"\n[Checking dataset: {dataset_id}]")
    
    try:
        tables = list(client.list_tables(f"wmt-supply-chain-obsl.{dataset_id}"))
        print(f"  Found {len(tables)} tables")
        
        for table in tables:
            table_name = table.table_id.lower()
            
            # Check if matches our patterns
            if any(pattern in table_name for pattern in target_patterns):
                full_table_id = f"wmt-supply-chain-obsl.{dataset_id}.{table.table_id}"
                
                print(f"\n  Checking: {table.table_id}")
                
                try:
                    # Get table schema
                    table_ref = client.get_table(full_table_id)
                    
                    # Look for timestamp columns
                    timestamp_cols = [
                        f.name for f in table_ref.schema
                        if any(kw in f.name.lower() for kw in [
                            'timestamp', 'receiving', 'gate', 'putaway', 'tup', 'delivery'
                        ])
                    ]
                    
                    # Look for date columns
                    date_cols = [
                        f.name for f in table_ref.schema
                        if f.field_type == 'DATE' and 'date' in f.name.lower()
                    ]
                    
                    if timestamp_cols or date_cols:
                        print(f"    Timestamp cols: {timestamp_cols[:5]}")
                        print(f"    Date cols: {date_cols[:3]}")
                        
                        # Check for 2026 data
                        if date_cols:
                            date_col = date_cols[0]
                            
                            query = f"""
                            SELECT 
                                MIN({date_col}) as min_date,
                                MAX({date_col}) as max_date
                            FROM `{full_table_id}`
                            LIMIT 1
                            """
                            
                            result = client.query(query).result()
                            row = next(result)
                            
                            print(f"    Date range: {row.min_date} to {row.max_date}")
                            
                            if row.max_date and row.max_date.year >= 2026:
                                print(f"    >>> HAS 2026 DATA! <<<")
                                
                                # Check for DC 6070
                                dc_col_candidates = [f.name for f in table_ref.schema if 'dc' in f.name.lower() or 'whse' in f.name.lower()]
                                
                                if dc_col_candidates:
                                    dc_col = dc_col_candidates[0]
                                    query_test = f"""
                                    SELECT COUNT(*) as count
                                    FROM `{full_table_id}`
                                    WHERE {dc_col} = 6070
                                      AND {date_col} BETWEEN '2026-05-07' AND '2026-05-13'
                                    LIMIT 1
                                    """
                                    
                                    result_test = client.query(query_test).result()
                                    row_test = next(result_test)
                                    
                                    if row_test.count > 0:
                                        print(f"    >>> DC 6070 MAY 2026: {row_test.count:,} records <<<")
                                        
                                        candidates.append({
                                            'table': full_table_id,
                                            'timestamp_cols': timestamp_cols,
                                            'date_range': f"{row.min_date} to {row.max_date}",
                                            'dc_6070_count': row_test.count
                                        })
                                
                except Exception as e:
                    print(f"    ERROR: {str(e)[:100]}")
                    
    except Exception as e:
        print(f"  ERROR accessing dataset: {e}")

# Print summary
print("\n" + "=" * 100)
print("CANDIDATES WITH 2026 DATA AND TIMESTAMPS")
print("=" * 100)

if candidates:
    for i, c in enumerate(candidates, 1):
        print(f"\n{i}. {c['table']}")
        print(f"   Date Range: {c['date_range']}")
        print(f"   DC 6070 (May 2026): {c['dc_6070_count']:,} records")
        print(f"   Timestamp Columns: {', '.join(c['timestamp_cols'][:5])}")
        
        # Sample a record to see what's in it
        print(f"\n   Sample Record:")
        sample_query = f"""
        SELECT *
        FROM `{c['table']}`
        WHERE {dc_col} = 6070
        LIMIT 1
        """
        try:
            result = client.query(sample_query).result()
            row = next(result)
            
            # Show timestamp fields
            for col in c['timestamp_cols'][:5]:
                if col in row:
                    val = row[col]
                    print(f"     {col}: {val}")
                    
        except Exception as e:
            print(f"     Could not sample: {e}")
else:
    print("\nNo tables found with 2026 data AND timestamp columns")
    print("This confirms the PO table issue - timestamps aren't available for 2026")

print("\n" + "=" * 100)
