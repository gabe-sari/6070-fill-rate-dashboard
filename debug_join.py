"""Test the actual query that the dashboard uses."""
import os
from dotenv import load_dotenv
from google.cloud import bigquery
from google.auth import default

load_dotenv()

billing_project = os.getenv("BQ_BILLING_PROJECT", "wmt-wmsc-dceng")
credentials, _ = default(quota_project_id=billing_project)
client = bigquery.Client(credentials=credentials, project=billing_project)

print("=" * 80)
print("Testing Dashboard Query (2026-05-02 to 2026-05-08)")
print("=" * 80)

# First, check if RCA data exists
print("\n[1] Checking RCA data...")
query = """
SELECT COUNT(*) as count
FROM `wmt-supply-chain-obsl.us_supplychain_obsl_tables.obsl_rca_data` rca
WHERE rca.WHSE_NBR = 6070
  AND rca.REVIEW_DATE BETWEEN '2026-05-02' AND '2026-05-08'
"""
result = client.query(query).result()
row = next(result)
print(f"  RCA records: {row.count:,}")

# Check if PO data exists
print("\n[2] Checking PO data...")
query = """
SELECT COUNT(*) as count
FROM `wmt-supply-chain-obsl.us_supplychain_obsl_it_tables.obsl_po_data` po
WHERE po.DC_NBR = 6070
  AND po.receiving_timestamp IS NOT NULL
"""
result = client.query(query).result()
row = next(result)
print(f"  PO records (with timestamps): {row.count:,}")

# Check the JOIN
print("\n[3] Testing JOIN (without receiving_timestamp filter)...")
query = """
SELECT COUNT(*) as count
FROM `wmt-supply-chain-obsl.us_supplychain_obsl_it_tables.obsl_po_data` po
INNER JOIN `wmt-supply-chain-obsl.us_supplychain_obsl_tables.obsl_rca_data` rca
  ON po.DC_NBR = rca.WHSE_NBR
  AND CAST(po.OMS_PO_NBR AS STRING) = rca.OMS_PO_NBR
  AND po.prime_xref_item_nbr = rca.ITEM_NBR
WHERE po.DC_NBR = 6070
  AND rca.REVIEW_DATE BETWEEN '2026-05-02' AND '2026-05-08'
"""
result = client.query(query).result()
row = next(result)
print(f"  Joined records: {row.count:,}")

if row.count == 0:
    print("\n  [PROBLEM] JOIN returns 0 rows!")
    print("  This means PO and RCA records don't match on join keys")
    
    print("\n[4] Checking sample RCA data structure...")
    query = """
    SELECT 
      WHSE_NBR,
      OMS_PO_NBR,
      ITEM_NBR,
      REVIEW_DATE
    FROM `wmt-supply-chain-obsl.us_supplychain_obsl_tables.obsl_rca_data`
    WHERE WHSE_NBR = 6070
      AND REVIEW_DATE = '2026-05-08'
    LIMIT 5
    """
    result = client.query(query).result()
    print(f"\n  Sample RCA records:")
    for row in result:
        print(f"    DC={row.WHSE_NBR}, PO={row.OMS_PO_NBR}, Item={row.ITEM_NBR}, Date={row.REVIEW_DATE}")
    
    print("\n[5] Checking sample PO data structure...")
    query = """
    SELECT 
      DC_NBR,
      OMS_PO_NBR,
      prime_xref_item_nbr,
      order_dt
    FROM `wmt-supply-chain-obsl.us_supplychain_obsl_it_tables.obsl_po_data`
    WHERE DC_NBR = 6070
    LIMIT 5
    """
    result = client.query(query).result()
    print(f"\n  Sample PO records:")
    for row in result:
        print(f"    DC={row.DC_NBR}, PO={row.OMS_PO_NBR}, Item={row.prime_xref_item_nbr}, Date={row.order_dt}")

else:
    print(f"\n  [SUCCESS] JOIN works! {row.count:,} records")
    
    # Now check with receiving_timestamp filter
    print("\n[4] Testing with receiving_timestamp filter...")
    query = """
    SELECT COUNT(*) as count
    FROM `wmt-supply-chain-obsl.us_supplychain_obsl_it_tables.obsl_po_data` po
    INNER JOIN `wmt-supply-chain-obsl.us_supplychain_obsl_tables.obsl_rca_data` rca
      ON po.DC_NBR = rca.WHSE_NBR
      AND CAST(po.OMS_PO_NBR AS STRING) = rca.OMS_PO_NBR
      AND po.prime_xref_item_nbr = rca.ITEM_NBR
    WHERE po.DC_NBR = 6070
      AND rca.REVIEW_DATE BETWEEN '2026-05-02' AND '2026-05-08'
      AND po.receiving_timestamp IS NOT NULL
    """
    result = client.query(query).result()
    row = next(result)
    print(f"  With timestamp filter: {row.count:,}")
    
    if row.count == 0:
        print("\n  [PROBLEM] receiving_timestamp filter eliminates all records!")
        print("  The PO table might not have receiving_timestamp for these records")

print("\n" + "=" * 80)
