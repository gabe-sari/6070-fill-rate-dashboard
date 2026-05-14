"""
Test all available GCP projects to find which ones allow BigQuery query execution.
"""
import os
import sys
from dotenv import load_dotenv

# Load environment
load_dotenv()

# List of projects to test
PROJECTS_TO_TEST = [
    "wmt-ce-core-playground-dev",
    "wmt-supply-chain-obsl",
    "wmt-us-atlas-reporting-prod",
    "gcp-e2e-fillrate-external-user",
    "gcp-dcengineering-hub",
    "gcp-dl-sc-obsl-prod-wmt-us-read",
]

print("=" * 80)
print("BigQuery Project Permission Validator")
print("=" * 80)
print(f"\nTesting {len(PROJECTS_TO_TEST)} projects for query execution permissions...\n")

# Check credentials exist
creds_path = os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
if not creds_path:
    print("[ERROR] GOOGLE_APPLICATION_CREDENTIALS not set in .env")
    sys.exit(1)

expanded_path = os.path.expandvars(creds_path)
print(f"[INFO] Using credentials: {expanded_path}")

if not os.path.exists(expanded_path):
    print(f"[ERROR] Credentials file not found at: {expanded_path}")
    print(f"\nRun this first:")
    print(f"  gcloud auth application-default login")
    sys.exit(1)

print(f"[OK] Credentials file found ({os.path.getsize(expanded_path)} bytes)\n")

# Import BigQuery
try:
    from google.cloud import bigquery
    from google.auth import default
    import google.auth.exceptions
except ImportError as e:
    print(f"[ERROR] Missing library: {e}")
    print(f"\nRun: uv pip install google-cloud-bigquery db-dtypes")
    sys.exit(1)

print("-" * 80)

# Test query - very simple, low cost
TEST_QUERY = """
SELECT 1 as test_value
LIMIT 1
"""

results = []

for project in PROJECTS_TO_TEST:
    print(f"\n[{project}]")
    print(f"  Testing query execution...")
    
    try:
        # Load credentials with this project as quota project
        credentials, _ = default(quota_project_id=project)
        
        # Create client with this project for billing
        client = bigquery.Client(
            credentials=credentials,
            project=project
        )
        
        # Try to run a simple query
        query_job = client.query(TEST_QUERY)
        result = query_job.result()
        
        # If we get here, it worked!
        row = next(result)
        print(f"  [SUCCESS] Query executed! (test_value={row.test_value})")
        print(f"  [OK] This project CAN be used for billing!")
        results.append({
            "project": project,
            "status": "SUCCESS",
            "error": None
        })
        
    except google.auth.exceptions.RefreshError as e:
        print(f"  [AUTH ERROR] Credentials issue: {str(e)[:100]}")
        results.append({
            "project": project,
            "status": "AUTH_ERROR",
            "error": str(e)[:100]
        })
        
    except Exception as e:
        error_str = str(e)
        
        # Parse common error types
        if "403" in error_str or "USER_PROJECT_DENIED" in error_str:
            print(f"  [PERMISSION DENIED] No query execution rights")
            results.append({
                "project": project,
                "status": "NO_PERMISSION",
                "error": "403 Permission Denied"
            })
        elif "400" in error_str or "ProjectId must be non-empty" in error_str:
            print(f"  [INVALID PROJECT] Project ID issue")
            results.append({
                "project": project,
                "status": "INVALID",
                "error": "Invalid project ID"
            })
        elif "404" in error_str or "not found" in error_str.lower():
            print(f"  [NOT FOUND] Project doesn't exist or no access")
            results.append({
                "project": project,
                "status": "NOT_FOUND",
                "error": "Project not found"
            })
        else:
            print(f"  [ERROR] {str(e)[:150]}")
            results.append({
                "project": project,
                "status": "ERROR",
                "error": str(e)[:150]
            })

# Print summary
print("\n" + "=" * 80)
print("SUMMARY")
print("=" * 80)

successful = [r for r in results if r["status"] == "SUCCESS"]
permission_denied = [r for r in results if r["status"] == "NO_PERMISSION"]
errors = [r for r in results if r["status"] not in ["SUCCESS", "NO_PERMISSION"]]

if successful:
    print(f"\n[SUCCESS] PROJECTS THAT WORK ({len(successful)}):")
    for r in successful:
        print(f"   • {r['project']}")
    
    print(f"\n[RECOMMENDATION]")
    print(f"   Use one of the successful projects above!")
    print(f"\n   Update .env:")
    print(f"   BQ_BILLING_PROJECT={successful[0]['project']}")
    
else:
    print(f"\n[FAILED] NO PROJECTS ALLOW QUERY EXECUTION")

if permission_denied:
    print(f"\n[WARNING] PERMISSION DENIED ({len(permission_denied)}):")
    for r in permission_denied:
        print(f"   • {r['project']} - {r['error']}")

if errors:
    print(f"\n[ERROR] OTHER ERRORS ({len(errors)}):")
    for r in errors:
        print(f"   • {r['project']} - {r['status']}: {r['error']}")

# Test OBSL data access from successful project
if successful:
    print("\n" + "=" * 80)
    print("TESTING OBSL DATA ACCESS")
    print("=" * 80)
    
    billing_project = successful[0]["project"]
    print(f"\nUsing billing project: {billing_project}")
    print(f"Querying OBSL tables from: wmt-supply-chain-obsl\n")
    
    try:
        credentials, _ = default(quota_project_id=billing_project)
        client = bigquery.Client(credentials=credentials, project=billing_project)
        
        # Query OBSL data
        obsl_query = """
        SELECT COUNT(*) as row_count
        FROM `wmt-supply-chain-obsl.us_supplychain_obsl_tables.obsl_rca_data`
        WHERE REVIEW_DATE >= '2024-04-01'
          AND REVIEW_DATE <= '2024-04-07'
        LIMIT 1
        """
        
        print("[INFO] Running test query on OBSL data...")
        query_job = client.query(obsl_query)
        result = query_job.result()
        row = next(result)
        
        print(f"[SUCCESS] OBSL data query worked!")
        print(f"[INFO] Found {row.row_count:,} rows for test date range")
        print(f"\n[SUCCESS] YOU'RE READY FOR BIGQUERY MODE!")
        print(f"\n[ACTION] Action Items:")
        print(f"   1. Update .env: BQ_BILLING_PROJECT={billing_project}")
        print(f"   2. Update .env: DATA_SOURCE=bigquery")
        print(f"   3. Restart server")
        print(f"   4. Multi-user deployment ready!")
        
    except Exception as e:
        print(f"[ERROR] OBSL data query failed: {e}")
        print(f"\nThis means:")
        print(f"  • You CAN run queries with {billing_project}")
        print(f"  • But you CANNOT access OBSL data tables")
        print(f"  • Stick with GDP mode for now")

else:
    print(f"\n[NEXT STEPS] NEXT STEPS:")
    print(f"   1. Request a service account from Supply Chain team")
    print(f"   2. OR continue using GDP mode (works great!)")
    print(f"   3. See: docs/BIGQUERY_PERMISSIONS_ISSUE.md")

print("\n" + "=" * 80)
