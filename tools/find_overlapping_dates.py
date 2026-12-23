"""Find date ranges where both PO and RCA tables overlap."""
import os
from dotenv import load_dotenv
from google.cloud import bigquery
from google.auth import default

load_dotenv()

billing_project = os.getenv("BQ_BILLING_PROJECT", "wmt-wmsc-dceng")
credentials, _ = default(quota_project_id=billing_project)
client = bigquery.Client(credentials=credentials, project=billing_project)

print("=" * 80)
print("Finding Overlapping Dates for PO + RCA JOIN")
print("=" * 80)

# Check PO table date range
print("\n[1] PO table date range...")
query = """
SELECT 
    MIN(order_dt) as min_date,
    MAX(order_dt) as max_date
FROM `wmt-supply-chain-obsl.us_supplychain_obsl_it_tables.obsl_po_data`
WHERE DC_NBR = 6070
"""
result = client.query(query).result()
row = next(result)
print(f"  PO table: {row.min_date} to {row.max_date}")
po_max = row.max_date

# Check RCA table date range
print("\n[2] RCA table date range...")
query = """
SELECT 
    MIN(REVIEW_DATE) as min_date,
    MAX(REVIEW_DATE) as max_date
FROM `wmt-supply-chain-obsl.us_supplychain_obsl_tables.obsl_rca_data`
WHERE WHSE_NBR = 6070
"""
result = client.query(query).result()
row = next(result)
print(f"  RCA table: {row.min_date} to {row.max_date}")
rca_min = row.min_date

# Find a date range that works for both
print("\n[3] Testing JOIN with 2024 dates (where PO data exists)...")
test_start = "2024-04-15"
test_end = "2024-04-21"

query = f"""
SELECT COUNT(*) as count
FROM `wmt-supply-chain-obsl.us_supplychain_obsl_it_tables.obsl_po_data` po
INNER JOIN `wmt-supply-chain-obsl.us_supplychain_obsl_tables.obsl_rca_data` rca
  ON po.DC_NBR = rca.WHSE_NBR
  AND CAST(po.OMS_PO_NBR AS STRING) = rca.OMS_PO_NBR
  AND po.prime_xref_item_nbr = rca.ITEM_NBR
WHERE po.DC_NBR = 6070
  AND rca.REVIEW_DATE BETWEEN '{test_start}' AND '{test_end}'
"""
result = client.query(query).result()
row = next(result)

print(f"\n  Testing {test_start} to {test_end}:")
print(f"  Joined records: {row.count:,}")

if row.count > 0:
    print(f"\n{'='*80}")
    print(f"SUCCESS! Use 2024 dates for testing")
    print(f"{'='*80}")
    print(f"\n  RECOMMENDED TEST DATES:")
    print(f"  Start: {test_start}")
    print(f"  End  : {test_end}")
    print(f"  DC   : 6070")
    print(f"\n  This will return {row.count:,} records!")
    
    # Get sample to verify it works
    print(f"\n[4] Sample joined data:")
    query = f"""
    SELECT 
      rca.REVIEW_DATE,
      rca.OMS_PO_NBR,
      rca.MISS_REASON,
      po.receiving_timestamp
    FROM `wmt-supply-chain-obsl.us_supplychain_obsl_it_tables.obsl_po_data` po
    INNER JOIN `wmt-supply-chain-obsl.us_supplychain_obsl_tables.obsl_rca_data` rca
      ON po.DC_NBR = rca.WHSE_NBR
      AND CAST(po.OMS_PO_NBR AS STRING) = rca.OMS_PO_NBR
      AND po.prime_xref_item_nbr = rca.ITEM_NBR
    WHERE po.DC_NBR = 6070
      AND rca.REVIEW_DATE BETWEEN '{test_start}' AND '{test_end}'
    LIMIT 5
    """
    result = client.query(query).result()
    for row in result:
        print(f"  {row.REVIEW_DATE} | PO {row.OMS_PO_NBR} | {row.MISS_REASON} | {row.receiving_timestamp}")

else:
    print("\n  [ERROR] Even 2024 dates don't work!")
    print("  The tables might not be linkable at all")

print("\n" + "=" * 80)
print("SOLUTION")
print("=" * 80)
print("\nThe PO table has 2024 data, RCA table has 2026 data.")
print("Options:")
print("  1. Use 2024 dates for testing (e.g., 2024-04-15 to 2024-04-21)")
print("  2. Use RCA table ONLY (skip PO join) for current data")
print("  3. Wait for PO table to be updated with 2026 data")
print("\n" + "=" * 80)
