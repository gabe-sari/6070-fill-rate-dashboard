"""Check if RCA table has timestamp fields."""
import os
from dotenv import load_dotenv
from google.cloud import bigquery
from google.auth import default

load_dotenv()

billing_project = os.getenv("BQ_BILLING_PROJECT", "wmt-wmsc-dceng")
credentials, _ = default(quota_project_id=billing_project)
client = bigquery.Client(credentials=credentials, project=billing_project)

print("=" * 80)
print("RCA Table - ALL Columns (looking for timestamps)")
print("=" * 80)

table = client.get_table("wmt-supply-chain-obsl.us_supplychain_obsl_tables.obsl_rca_data")

# Print all columns
print(f"\nTotal columns: {len(table.schema)}\n")
for i, field in enumerate(table.schema, 1):
    print(f"{i:3d}. {field.name:40s} ({field.field_type})")

# Look for timestamp-related columns
print("\n" + "=" * 80)
print("Timestamp-related columns:")
print("=" * 80)
timestamp_cols = [f for f in table.schema if 'time' in f.name.lower() or 'timestamp' in f.name.lower() or 'ts' in f.name.lower() or 'tup' in f.name.lower()]
for field in timestamp_cols:
    print(f"  - {field.name} ({field.field_type})")

# Get sample data to see what's available
print("\n" + "=" * 80)
print("Sample RCA record (checking for timestamp fields):")
print("=" * 80)

query = """
SELECT *
FROM `wmt-supply-chain-obsl.us_supplychain_obsl_tables.obsl_rca_data`
WHERE WHSE_NBR = 6070
  AND REVIEW_DATE = '2026-05-08'
LIMIT 1
"""

result = client.query(query).result()
row = next(result)

# Print all fields
for key, value in row.items():
    if value is not None and value != '' and value != 0:
        value_str = str(value)[:100]  # Truncate long values
        print(f"  {key}: {value_str}")

print("\n" + "=" * 80)
