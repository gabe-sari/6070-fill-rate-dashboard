"""Search for tables that might have timestamp data for 2026."""
import os
from dotenv import load_dotenv
from google.cloud import bigquery
from google.auth import default

load_dotenv()

billing_project = os.getenv("BQ_BILLING_PROJECT", "wmt-wmsc-dceng")
credentials, _ = default(quota_project_id=billing_project)
client = bigquery.Client(credentials=credentials, project=billing_project)

print("=" * 80)
print("Searching for OBSL Tables in wmt-supply-chain-obsl")
print("=" * 80)

# List all datasets
datasets = list(client.list_datasets("wmt-supply-chain-obsl"))

print(f"\nFound {len(datasets)} datasets:\n")

for dataset in datasets:
    dataset_id = dataset.dataset_id
    print(f"\n[Dataset: {dataset_id}]")
    
    # List tables in this dataset
    tables = list(client.list_tables(f"wmt-supply-chain-obsl.{dataset_id}"))
    
    for table in tables:
        # Only show OBSL-related tables
        if 'obsl' in table.table_id.lower():
            full_table_id = f"wmt-supply-chain-obsl.{dataset_id}.{table.table_id}"
            
            # Get table info
            table_ref = client.get_table(full_table_id)
            row_count = table_ref.num_rows if table_ref.num_rows else 0
            
            print(f"  - {table.table_id:50s} ({row_count:,} rows)")
            
            # Check if it has timestamp columns
            timestamp_cols = [f.name for f in table_ref.schema if 'time' in f.name.lower() or 'ts' in f.name.lower()]
            if timestamp_cols:
                print(f"    Timestamps: {', '.join(timestamp_cols[:5])}")

print("\n" + "=" * 80)
