"""Check column names in obsl-rca-all-channels-hist table."""
import os
from dotenv import load_dotenv
from google.cloud import bigquery
from google.auth import default

load_dotenv()

billing_project = os.getenv("BQ_BILLING_PROJECT", "wmt-wmsc-dceng")
credentials, _ = default(quota_project_id=billing_project)
client = bigquery.Client(credentials=credentials, project=billing_project)

table = client.get_table("wmt-supply-chain-obsl.us_supplychain_obsl_tables.obsl-rca-all-channels-hist")

# Check quantity columns
needed_cols = [
    'TTL_NEED', 'SYS_NEED', 'STR_NEED', 'BYR_NEED',
    'TTL_OUT', 'SYS_OUT', 'STR_OUT', 'BYR_OUT',
    'TTL_SHIP', 'SYS_SHIP', 'STR_SHIP', 'BYR_SHIP',
    'CAPPED', 'TTL_MISSED_CASES', 'OBSL_MISS_WHPK'
]

all_column_names = [f.name for f in table.schema]

print("Checking quantity columns:\n")
for col in needed_cols:
    exists = col in all_column_names
    status = "EXISTS" if exists else "MISSING"
    print(f"  {col:25s} : {status}")

# Find similar columns
print("\n\nSimilar columns in table:")
print("\nColumns with MISS:")
miss_cols = [c for c in all_column_names if 'MISS' in c.upper()]
for c in miss_cols:
    print(f"  - {c}")

print("\nColumns with NEED:")
need_cols = [c for c in all_column_names if 'NEED' in c.upper()]
for c in need_cols:
    print(f"  - {c}")

print("\nColumns with OUT:")
out_cols = [c for c in all_column_names if 'OUT' in c.upper() and 'ROUTE' not in c.upper()]
for c in out_cols:
    print(f"  - {c}")

print("\nColumns with SHIP:")
ship_cols = [c for c in all_column_names if 'SHIP' in c.upper()]
for c in ship_cols:
    print(f"  - {c}")
