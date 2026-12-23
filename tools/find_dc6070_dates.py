"""Find actual dates with data for DC 6070."""
import os
from dotenv import load_dotenv
from google.cloud import bigquery
from google.auth import default

load_dotenv()

billing_project = os.getenv("BQ_BILLING_PROJECT", "wmt-wmsc-dceng")
credentials, _ = default(quota_project_id=billing_project)
client = bigquery.Client(credentials=credentials, project=billing_project)

print("=" * 80)
print("Finding Data for DC 6070")
print("=" * 80)

# Check RCA table for DC 6070 (WHSE_NBR = DC_NBR)
print("\n[1] Checking RCA table for DC 6070...")
query = """
SELECT 
    MIN(REVIEW_DATE) as earliest,
    MAX(REVIEW_DATE) as latest,
    COUNT(DISTINCT REVIEW_DATE) as total_days,
    COUNT(*) as total_records
FROM `wmt-supply-chain-obsl.us_supplychain_obsl_tables.obsl_rca_data`
WHERE WHSE_NBR = 6070
"""

result = client.query(query).result()
row = next(result)

print(f"  Earliest date: {row.earliest}")
print(f"  Latest date  : {row.latest}")
print(f"  Total days   : {row.total_days:,}")
print(f"  Total records: {row.total_records:,}")

# Get recent dates with data
print(f"\n[2] Recent dates with data for DC 6070:")
query = """
SELECT 
    REVIEW_DATE,
    COUNT(*) as records,
    COUNT(DISTINCT MISS_REASON) as miss_reasons
FROM `wmt-supply-chain-obsl.us_supplychain_obsl_tables.obsl_rca_data`
WHERE WHSE_NBR = 6070
GROUP BY REVIEW_DATE
ORDER BY REVIEW_DATE DESC
LIMIT 15
"""

result = client.query(query).result()
rows = list(result)

if rows:
    print(f"\n  Date       | Records | Miss Reasons")
    print(f"  -----------+---------+-------------")
    for row in rows:
        print(f"  {row.REVIEW_DATE} | {row.records:>7,} | {row.miss_reasons:>12}")
    
    latest = rows[0]
    from datetime import timedelta
    start_date = latest.REVIEW_DATE - timedelta(days=6)
    
    print(f"\n{'='*80}")
    print(f"RECOMMENDATION: Use these dates in your dashboard")
    print(f"{'='*80}")
    print(f"\n  Start Date: {start_date}")
    print(f"  End Date  : {latest.REVIEW_DATE}")
    print(f"\n  DC Number : 6070")
    print(f"\n  This range has {rows[0].records:,} records for the latest date")
    
else:
    print("\n  [WARNING] No data found for DC 6070 in RCA table!")

print("\n" + "=" * 80)
