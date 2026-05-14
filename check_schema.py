"""Check OBSL table schema."""
import os
from dotenv import load_dotenv
from google.cloud import bigquery
from google.auth import default

load_dotenv()

billing_project = os.getenv("BQ_BILLING_PROJECT", "wmt-wmsc-dceng")
credentials, _ = default(quota_project_id=billing_project)
client = bigquery.Client(credentials=credentials, project=billing_project)

print("=" * 80)
print("OBSL Table Schema")
print("=" * 80)

# Get PO table schema
print("\n[1] obsl_po_data columns:")
table = client.get_table("wmt-supply-chain-obsl.us_supplychain_obsl_it_tables.obsl_po_data")
for field in table.schema[:20]:  # First 20 columns
    print(f"  - {field.name} ({field.field_type})")

print("\n[2] obsl_rca_data columns:")
table = client.get_table("wmt-supply-chain-obsl.us_supplychain_obsl_tables.obsl_rca_data")
for field in table.schema[:20]:  # First 20 columns
    print(f"  - {field.name} ({field.field_type})")

# Try to get sample data
print("\n[3] Sample query to find date columns...")
query = """
SELECT *
FROM `wmt-supply-chain-obsl.us_supplychain_obsl_it_tables.obsl_po_data`
LIMIT 1
"""

result = client.query(query).result()
row = next(result)

print("\n[4] Sample row (first 10 columns):")
for i, (key, value) in enumerate(row.items()):
    if i >= 10:
        break
    print(f"  {key}: {value}")

print("\n" + "=" * 80)
