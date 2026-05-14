"""Check for views that might have JSON fields."""
import os
from dotenv import load_dotenv
from google.cloud import bigquery
from google.auth import default

load_dotenv()

billing_project = os.getenv("BQ_BILLING_PROJECT", "wmt-wmsc-dceng")
credentials, _ = default(quota_project_id=billing_project)
client = bigquery.Client(credentials=credentials, project=billing_project)

print("=" * 80)
print("Checking for VIEWS with JSON fields")
print("=" * 80)

datasets = [
    "us_supplychain_obsl_tables",
    "us_supplychain_obsl_it_tables"
]

for dataset_id in datasets:
    print(f"\n[{dataset_id}]")
    
    try:
        tables = list(client.list_tables(f"wmt-supply-chain-obsl.{dataset_id}"))
        
        views = [t for t in tables if t.table_type == 'VIEW']
        regular_tables = [t for t in tables if t.table_type == 'TABLE']
        
        print(f"  Regular tables: {len(regular_tables)}")
        print(f"  Views: {len(views)}")
        
        if views:
            print(f"\n  Sample views:")
            for view in views[:10]:
                print(f"    - {view.table_id}")
                
    except Exception as e:
        print(f"  ERROR: {e}")

# Based on CSV, let's check if the existing table has ALL columns from GDP
print("\n" + "=" * 80)
print("Checking what columns GDP CSV has vs BigQuery")
print("=" * 80)

gdp_columns_from_csv = [
    "Review Date", "Week Start Date", "Walmart Week",
    "Item Number", "Item Description", "Pack Type",
    "Shipment JSON",  # ← This is in GDP!
    "Receiving JSON",  # ← This is in GDP!
    "Tup Snapshot Ts",  # ← This is in GDP!
    "Receiving Timestamp", "Del Gate In Timestamp", "Putaway Timestamp"
]

print("\nGDP CSV has these columns that we haven't found in BigQuery:")
print("  - Shipment JSON")
print("  - Receiving JSON")  
print("  - Tup Snapshot Ts")

print("\n" + "=" * 80)
print("RECOMMENDATION")
print("=" * 80)
print("""
GDP is likely:
1. Using a materialized view or stored procedure we haven't found
2. Joining with WMS/shipment tables from a different project
3. Constructing JSON from event tables in real-time

ACTION ITEMS:
- Ask GDP team: "What table/view/procedure do you use to get Shipment JSON?"
- Ask: "Where is the Tup Snapshot Ts field coming from?"
- Check if there's a 'gdp_detailed_export' view or similar
- Look for WMS shipment event tables
""")
