"""
Quick script to find what date ranges have OBSL data in BigQuery.
"""
import os
from dotenv import load_dotenv
from google.cloud import bigquery
from google.auth import default
from datetime import datetime, timedelta

load_dotenv()

print("=" * 80)
print("Finding OBSL Data Date Ranges")
print("=" * 80)

# Setup client
billing_project = os.getenv("BQ_BILLING_PROJECT", "wmt-wmsc-dceng")
credentials, _ = default(quota_project_id=billing_project)
client = bigquery.Client(credentials=credentials, project=billing_project)

# Check latest and earliest data
print("\n[1] Checking latest available data...")
query = """
SELECT 
    MIN(OBSL_REVIEW_DATE) as earliest_date,
    MAX(OBSL_REVIEW_DATE) as latest_date,
    COUNT(DISTINCT OBSL_REVIEW_DATE) as total_days,
    COUNT(*) as total_records
FROM `wmt-supply-chain-obsl.us_supplychain_obsl_it_tables.obsl_po_data`
"""

result = client.query(query).result()
row = next(result)

print(f"\n[INFO] OBSL PO Data Table:")
print(f"  Earliest date: {row.earliest_date}")
print(f"  Latest date  : {row.latest_date}")
print(f"  Total days   : {row.total_days:,}")
print(f"  Total records: {row.total_records:,}")

# Check recent data for DC 6070
print(f"\n[2] Checking recent data for DC 6070...")
query = """
SELECT 
    OBSL_REVIEW_DATE as review_date,
    COUNT(*) as record_count
FROM `wmt-supply-chain-obsl.us_supplychain_obsl_it_tables.obsl_po_data`
WHERE DC_NBR = '6070'
  AND OBSL_REVIEW_DATE >= DATE_SUB(CURRENT_DATE(), INTERVAL 30 DAY)
GROUP BY OBSL_REVIEW_DATE
ORDER BY OBSL_REVIEW_DATE DESC
LIMIT 10
"""

result = client.query(query).result()
rows = list(result)

if rows:
    print(f"\n[SUCCESS] Found {len(rows)} recent dates with data:")
    print(f"\n  Date       | Records")
    print(f"  -----------+----------")
    for row in rows:
        print(f"  {row.review_date} | {row.record_count:,}")
    
    latest = rows[0]
    print(f"\n[RECOMMENDATION] Use these dates in your dashboard:")
    print(f"  Start Date: {latest.review_date - timedelta(days=6)}")
    print(f"  End Date  : {latest.review_date}")
else:
    print("\n[WARNING] No recent data found for DC 6070")
    print("Trying all DCs...")
    
    query = """
    SELECT 
        DC_NBR,
        MAX(OBSL_REVIEW_DATE) as latest_date,
        COUNT(*) as record_count
    FROM `wmt-supply-chain-obsl.us_supplychain_obsl_it_tables.obsl_po_data`
    WHERE OBSL_REVIEW_DATE >= DATE_SUB(CURRENT_DATE(), INTERVAL 30 DAY)
    GROUP BY DC_NBR
    ORDER BY latest_date DESC
    LIMIT 10
    """
    
    result = client.query(query).result()
    rows = list(result)
    
    if rows:
        print(f"\n[INFO] DCs with recent data:")
        for row in rows:
            print(f"  DC {row.DC_NBR}: latest {row.latest_date} ({row.record_count:,} records)")

print("\n" + "=" * 80)
