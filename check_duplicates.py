"""Check for duplicates and date ranges in obsl-rca-all-channels-hist."""
import os
from dotenv import load_dotenv
from google.cloud import bigquery
from google.auth import default

load_dotenv()

billing_project = os.getenv("BQ_BILLING_PROJECT", "wmt-wmsc-dceng")
credentials, _ = default(quota_project_id=billing_project)
client = bigquery.Client(credentials=credentials, project=billing_project)

print("=" * 80)
print("CHECKING obsl-rca-all-channels-hist TABLE")
print("=" * 80)

# Check date range
print("\n1. Date Range Check:")
query_dates = """
SELECT 
    MIN(REVIEW_DATE) as min_review_date,
    MAX(REVIEW_DATE) as max_review_date,
    COUNT(*) as total_rows,
    COUNT(DISTINCT REVIEW_DATE) as distinct_dates
FROM `wmt-supply-chain-obsl.us_supplychain_obsl_tables.obsl-rca-all-channels-hist`
WHERE WHSE_NBR = 6070
"""

result = client.query(query_dates).result()
row = next(result)
print(f"  Review Date Range: {row.min_review_date} to {row.max_review_date}")
print(f"  Total Rows for DC 6070: {row.total_rows:,}")
print(f"  Distinct Review Dates: {row.distinct_dates}")

# Check for 2026-05-08 specifically
print("\n2. Records for 2026-05-08:")
query_specific = """
SELECT 
    COUNT(*) as total_records,
    COUNT(DISTINCT ITEM_NBR) as distinct_items,
    COUNT(DISTINCT STORE_NBR) as distinct_stores,
    COUNT(DISTINCT CONCAT(CAST(ITEM_NBR AS STRING), '-', CAST(STORE_NBR AS STRING))) as item_store_combos
FROM `wmt-supply-chain-obsl.us_supplychain_obsl_tables.obsl-rca-all-channels-hist`
WHERE WHSE_NBR = 6070
  AND REVIEW_DATE = '2026-05-08'
"""

result = client.query(query_specific).result()
row = next(result)
print(f"  Total Records: {row.total_records:,}")
print(f"  Distinct Items: {row.distinct_items:,}")
print(f"  Distinct Stores: {row.distinct_stores:,}")
print(f"  Item-Store Combinations: {row.item_store_combos:,}")

if row.total_records > row.item_store_combos:
    print(f"  WARNING: {row.total_records - row.item_store_combos:,} DUPLICATE item-store combinations!")

# Check for actual duplicates
print("\n3. Checking for Exact Duplicates (same item, store, date):")
query_dupes = """
SELECT 
    REVIEW_DATE,
    ITEM_NBR,
    STORE_NBR,
    COUNT(*) as occurrence_count
FROM `wmt-supply-chain-obsl.us_supplychain_obsl_tables.obsl-rca-all-channels-hist`
WHERE WHSE_NBR = 6070
  AND REVIEW_DATE = '2026-05-08'
GROUP BY REVIEW_DATE, ITEM_NBR, STORE_NBR
HAVING COUNT(*) > 1
ORDER BY occurrence_count DESC
LIMIT 10
"""

result = client.query(query_dupes).result()
dupes = list(result)

if dupes:
    print(f"  Found {len(dupes)} duplicate combinations (showing top 10):")
    for d in dupes[:10]:
        print(f"    Item {d.ITEM_NBR}, Store {d.STORE_NBR}: {d.occurrence_count} occurrences")
else:
    print("  No duplicates found! Each item-store-date combination is unique.")

# Sample a duplicate to see why
if dupes:
    print("\n4. Sample Duplicate Record Details:")
    sample_item = dupes[0].ITEM_NBR
    sample_store = dupes[0].STORE_NBR
    
    query_sample = f"""
    SELECT 
        REVIEW_DATE,
        ITEM_NBR,
        ITEM_DESC,
        STORE_NBR,
        OMS_PO_NBR,
        miss_reason,
        miss_sub_reason,
        OBSL_MISS_WHPK,
        TTL_NEED,
        shipment_json
    FROM `wmt-supply-chain-obsl.us_supplychain_obsl_tables.obsl-rca-all-channels-hist`
    WHERE WHSE_NBR = 6070
      AND REVIEW_DATE = '2026-05-08'
      AND ITEM_NBR = {sample_item}
      AND STORE_NBR = {sample_store}
    LIMIT 5
    """
    
    result = client.query(query_sample).result()
    print(f"  Item {sample_item}, Store {sample_store}:")
    for i, r in enumerate(result, 1):
        print(f"\n  Record {i}:")
        print(f"    PO Number: {r.OMS_PO_NBR}")
        print(f"    Miss Reason: {r.miss_reason} / {r.miss_sub_reason}")
        print(f"    OBSL Miss: {r.OBSL_MISS_WHPK}")
        print(f"    Has JSON: {'Yes' if r.shipment_json else 'No'}")

# Compare with GDP CSV count
print("\n" + "=" * 80)
print("COMPARISON WITH GDP CSV")
print("=" * 80)
print("\nGDP CSV (from your file):")
print("  Review Date: 2026-05-08")
print("  Appears to have store-level records")
print("\nBigQuery obsl-rca-all-channels-hist:")
print(f"  Review Date: 2026-05-08")
print(f"  Records: {row.total_records:,}")
print(f"  Unique Item-Store combinations: {row.item_store_combos:,}")

if row.total_records > row.item_store_combos:
    print("\nPOSSIBLE REASON FOR DUPLICATES:")
    print("  - Multiple PO numbers for same item/store/date")
    print("  - Different miss reasons for same item")
    print("  - Multiple shipments/deliveries")
    print("\nRECOMMENDATION:")
    print("  - GDP might be filtering or aggregating these records")
    print("  - We might need to add PO_NBR to make records unique")
    print("  - Or aggregate by item/store/date to match GDP exactly")

print("\n" + "=" * 80)
