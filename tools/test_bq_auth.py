"""Quick test to verify BigQuery authentication and access."""
import os
import sys
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

print("BigQuery Authentication Check\n" + "="*70)

# Check environment variables
print("\n[1] Checking environment variables...")
data_source = os.getenv("DATA_SOURCE", "not set")
print(f"   DATA_SOURCE: {data_source}")

if data_source != "bigquery":
    print(f"   [WARNING] DATA_SOURCE is '{data_source}', should be 'bigquery'")
    print(f"   Update your .env file: DATA_SOURCE=bigquery")
else:
    print("   [OK] DATA_SOURCE is set to bigquery")

# Check credentials path
creds_path = os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
print("\n[2] Checking credentials path...")
print(f"   GOOGLE_APPLICATION_CREDENTIALS: {creds_path or 'not set'}")

if not creds_path:
    print("   [ERROR] GOOGLE_APPLICATION_CREDENTIALS not set!")
    print("   Set it in .env to:")
    print("   GOOGLE_APPLICATION_CREDENTIALS=%APPDATA%\\gcloud\\application_default_credentials.json")
    sys.exit(1)

# Expand environment variables in path
expanded_path = os.path.expandvars(creds_path)
print(f"   Expanded path: {expanded_path}")

# Check if file exists
if Path(expanded_path).exists():
    print(f"   [OK] Credentials file exists!")
    print(f"   Size: {Path(expanded_path).stat().st_size} bytes")
else:
    print(f"   [ERROR] Credentials file NOT FOUND!")
    print(f"\n   You need to authenticate with gcloud:")
    print(f"   1. Run: gcloud auth application-default login")
    print(f"   2. Select your Walmart email")
    print(f"   3. Click 'Allow'")
    print(f"\n   This will create the file at: {expanded_path}")
    sys.exit(1)

# Try to import BigQuery client
print(f"\n[3] Checking BigQuery library...")
try:
    from google.cloud import bigquery
    print("   [OK] google-cloud-bigquery is installed")
except ImportError as e:
    print(f"   [ERROR] google-cloud-bigquery NOT installed!")
    print(f"   Run: uv pip install google-cloud-bigquery db-dtypes")
    sys.exit(1)

# Try to create a client
print(f"\n[4] Testing BigQuery connection...")
try:
    from google.oauth2 import service_account
    from google.auth import default
    import google.auth
    
    # Load credentials with quota project
    billing_project = os.getenv("BQ_BILLING_PROJECT", "gcp-dcengineering-hub")
    
    credentials, project = default(quota_project_id=billing_project)
    
    client = bigquery.Client(credentials=credentials, project=billing_project)
    print(f"   [OK] BigQuery client created successfully!")
    print(f"   Billing Project: {client.project}")
    print(f"   Data Project: {os.getenv('BQ_PROJECT', 'wmt-supply-chain-obsl')}")
    
    # Try a simple query (list datasets)
    print(f"\n[5] Testing query permissions...")
    bq_data_project = os.getenv("BQ_PROJECT", "wmt-supply-chain-obsl")
    query = f"""
    SELECT COUNT(*) as test_count
    FROM `{bq_data_project}.us_supplychain_obsl_tables.obsl_rca_data`
    WHERE REVIEW_DATE >= '2024-04-01'
      AND REVIEW_DATE <= '2024-04-07'
    LIMIT 1
    """
    
    result = client.query(query).result()
    row = next(result)
    print(f"   [OK] Query successful!")
    print(f"   Test row count: {row.test_count:,}")
    
    print(f"\n" + "="*70)
    print("SUCCESS! You're ready to use BigQuery!")
    print("="*70)
    print(f"\nNext step: Test data fetch")
    print(f"   python fetch_gdp_bq.py --dc 6070 --start 2024-04-01 --end 2024-04-07")
    
except Exception as e:
    print(f"   [ERROR] BigQuery connection failed!")
    print(f"   Error: {e}")
    print(f"\n   Troubleshooting:")
    print(f"   1. Make sure you ran: gcloud auth application-default login")
    print(f"   2. Check you have AD group: gcp-sc-obsl-read")
    print(f"   3. Verify you're on Walmart VPN or Eagle WiFi")
    sys.exit(1)
