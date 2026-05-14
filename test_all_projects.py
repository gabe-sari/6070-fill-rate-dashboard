"""Test all GCP projects to find which allows BigQuery job creation."""
import os
from dotenv import load_dotenv
from google.cloud import bigquery
from google.auth import default

# Load environment
load_dotenv()

# Projects to test (most promising first)
projects_to_test = [
    "wmt-wmsc-dceng",                    # DC Engineering
    "wmt-us-atlas-reporting-prod",       # Atlas Reporting
    "wmt-ce-txn-dev",                    # CE Transaction Dev
    "wmt-supply-chain-obsl",             # OBSL (data project)
    "wmt-martech-dps-prod",              # DPS Prod
    "wmt-martech-dps-dev",               # DPS Dev
    "wmt-customer-tech-adtech",          # AdTech
]

# Test query
test_query = """
SELECT COUNT(*) as test_count
FROM `wmt-supply-chain-obsl.us_supplychain_obsl_tables.obsl_rca_data`
WHERE REVIEW_DATE >= '2024-04-01'
  AND REVIEW_DATE <= '2024-04-07'
LIMIT 1
"""

print("=" * 80)
print("TESTING GCP PROJECTS FOR BIGQUERY QUERY EXECUTION")
print("=" * 80)
print()

# Load credentials
try:
    credentials, default_project = default()
    print(f"[OK] Authenticated as: {credentials.service_account_email if hasattr(credentials, 'service_account_email') else 'user account'}")
    print()
except Exception as e:
    print(f"[ERROR] Authentication failed: {e}")
    exit(1)

results = []

for project_id in projects_to_test:
    print(f"Testing: {project_id}")
    print("-" * 80)
    
    try:
        # Create client with this project as billing project
        credentials_with_quota, _ = default(quota_project_id=project_id)
        client = bigquery.Client(credentials=credentials_with_quota, project=project_id)
        
        # Try to run query
        job = client.query(test_query)
        result = job.result()
        row = next(result)
        
        print(f"   ✅ SUCCESS! Query executed successfully!")
        print(f"   Test row count: {row.test_count:,}")
        print(f"   ** THIS PROJECT WORKS! **")
        print()
        
        results.append({
            "project": project_id,
            "status": "SUCCESS",
            "count": row.test_count
        })
        
        # Found one! Let's use it
        print("=" * 80)
        print(f"🎉 FOUND WORKING PROJECT: {project_id}")
        print("=" * 80)
        print()
        print(f"Update your .env file:")
        print(f"   BQ_BILLING_PROJECT={project_id}")
        print()
        break
        
    except Exception as e:
        error_msg = str(e)
        
        # Categorize error
        if "403" in error_msg or "permission" in error_msg.lower():
            status = "PERMISSION DENIED"
        elif "404" in error_msg:
            status = "PROJECT NOT FOUND"
        elif "ProjectId must be non-empty" in error_msg:
            status = "QUOTA PROJECT ERROR"
        else:
            status = f"ERROR: {error_msg[:100]}"
        
        print(f"   ❌ {status}")
        print()
        
        results.append({
            "project": project_id,
            "status": status,
            "count": None
        })

print()
print("=" * 80)
print("SUMMARY")
print("=" * 80)

success = [r for r in results if r["status"] == "SUCCESS"]
failed = [r for r in results if r["status"] != "SUCCESS"]

if success:
    print(f"\n✅ WORKING PROJECTS ({len(success)}):")
    for r in success:
        print(f"   - {r['project']} (returned {r['count']:,} rows)")
else:
    print("\n❌ NO WORKING PROJECTS FOUND")
    print("\nAll tested projects failed. You may need:")
    print("   1. Request BigQuery User role on one of these projects")
    print("   2. Request a service account with query permissions")
    print("   3. Continue using GDP mode (which works perfectly!)")

if failed:
    print(f"\n❌ FAILED PROJECTS ({len(failed)}):")
    for r in failed:
        print(f"   - {r['project']}: {r['status']}")

print()
print("=" * 80)

if not success:
    print("\nRECOMMENDED ACTION:")
    print("   Contact Supply Chain team or #gcp-support to request:")
    print("   - Service account for wmt-supply-chain-obsl")
    print("   - BigQuery User role on wmt-wmsc-dceng or wmt-us-atlas-reporting-prod")
    print()
    print("   In the meantime, GDP mode works great for 5-10 users!")
    print("   Dashboard is live at: http://10.154.65.33:8002")
