"""Find tables with Shipment JSON and Receiving JSON fields."""
import os
from dotenv import load_dotenv
from google.cloud import bigquery
from google.auth import default

load_dotenv()

billing_project = os.getenv("BQ_BILLING_PROJECT", "wmt-wmsc-dceng")
credentials, _ = default(quota_project_id=billing_project)
client = bigquery.Client(credentials=credentials, project=billing_project)

print("=" * 80)
print("Searching for tables with JSON fields (Shipment JSON, Receiving JSON)")
print("=" * 80)

datasets = [
    "us_supplychain_obsl_tables",
    "us_supplychain_obsl_it_tables"
]

tables_with_json = []

for dataset_id in datasets:
    print(f"\n[Dataset: {dataset_id}]")
    
    try:
        tables = list(client.list_tables(f"wmt-supply-chain-obsl.{dataset_id}"))
        
        for table in tables:
            # Focus on RCA and PO tables
            if any(keyword in table.table_id.lower() for keyword in ['rca', 'po', 'ship', 'recv']):
                try:
                    full_table_id = f"wmt-supply-chain-obsl.{dataset_id}.{table.table_id}"
                    table_ref = client.get_table(full_table_id)
                    
                    # Look for JSON columns
                    json_cols = [f for f in table_ref.schema if 'json' in f.name.lower()]
                    
                    if json_cols:
                        print(f"  ✓ {table.table_id}")
                        for col in json_cols:
                            print(f"      - {col.name} ({col.field_type})")
                        
                        tables_with_json.append({
                            'table': full_table_id,
                            'json_columns': [c.name for c in json_cols]
                        })
                        
                except Exception as e:
                    pass
                    
    except Exception as e:
        print(f"  ERROR: {e}")

print("\n" + "=" * 80)
print("SUMMARY - Tables with JSON fields")
print("=" * 80)

if tables_with_json:
    for t in tables_with_json:
        print(f"\n{t['table']}")
        print(f"  JSON columns: {', '.join(t['json_columns'])}")
        
    # Sample one record to see structure
    print("\n" + "=" * 80)
    print("SAMPLE DATA from first table with JSON")
    print("=" * 80)
    
    sample_table = tables_with_json[0]['table']
    json_col = tables_with_json[0]['json_columns'][0]
    
    query = f"""
    SELECT {json_col}
    FROM `{sample_table}`
    WHERE {json_col} IS NOT NULL
    LIMIT 1
    """
    
    try:
        result = client.query(query).result()
        row = next(result)
        print(f"\nSample {json_col}:")
        print(row[json_col][:500] if len(str(row[json_col])) > 500 else row[json_col])
    except Exception as e:
        print(f"Could not sample: {e}")
else:
    print("\nNo tables found with JSON columns")
    print("JSON fields might be in different datasets or have different naming")

print("\n" + "=" * 80)
