"""
Test BigQuery access using the EXACT same method as the BigQuery console.
This uses your default gcloud credentials without forcing a quota project.
"""
import os
from dotenv import load_dotenv

load_dotenv()

print("=" * 80)
print("BigQuery Console Method Test")
print("=" * 80)
print("\nThis test uses the SAME authentication as BigQuery console UI\n")

try:
    from google.cloud import bigquery
    from google.auth import default
    
    # Use default credentials WITHOUT forcing a quota project
    # This matches how BigQuery console authenticates
    print("[1] Loading default credentials...")
    credentials, default_project = default()
    
    print(f"[OK] Authenticated as: {credentials.service_account_email if hasattr(credentials, 'service_account_email') else 'user account'}")
    print(f"[OK] Default project: {default_project}")
    
    # Create client using default project (like console does)
    print(f"\n[2] Creating BigQuery client...")
    client = bigquery.Client(credentials=credentials, project=default_project)
    print(f"[OK] Client created for project: {client.project}")
    
    # Test 1: Simple query (no external data)
    print(f"\n[3] Testing simple query...")
    simple_query = "SELECT 1 as test_value"
    
    result = client.query(simple_query).result()
    row = next(result)
    print(f"[SUCCESS] Simple query worked! test_value={row.test_value}")
    
    # Test 2: Query OBSL data
    print(f"\n[4] Testing OBSL data access...")
    obsl_query = """
    SELECT COUNT(*) as row_count
    FROM `wmt-supply-chain-obsl.us_supplychain_obsl_tables.obsl_rca_data`
    WHERE REVIEW_DATE >= '2024-04-01'
      AND REVIEW_DATE <= '2024-04-07'
    LIMIT 1
    """
    
    result = client.query(obsl_query).result()
    row = next(result)
    print(f"[SUCCESS] OBSL query worked! row_count={row.row_count:,}")
    
    # Test 3: Full query like our dashboard uses
    print(f"\n[5] Testing full dashboard query...")
    full_query = """
    SELECT 
        po.DC_NBR,
        po.VENDOR_NBR,
        po.PO_NBR,
        po.DEPT_NBR,
        po.CATEGORY_NBR,
        po.OBSL_REVIEW_DATE,
        rca.MISS_REASON,
        rca.MISS_SUB_REASON,
        COUNT(*) as record_count
    FROM `wmt-supply-chain-obsl.us_supplychain_obsl_it_tables.obsl_po_data` po
    LEFT JOIN `wmt-supply-chain-obsl.us_supplychain_obsl_tables.obsl_rca_data` rca
        ON po.DC_NBR = rca.DC_NBR
        AND po.VENDOR_NBR = rca.VENDOR_NBR
        AND po.PO_NBR = rca.PO_NBR
        AND po.DEPT_NBR = rca.DEPT_NBR
        AND po.CATEGORY_NBR = rca.CATEGORY_NBR
        AND po.OBSL_REVIEW_DATE = rca.REVIEW_DATE
    WHERE po.DC_NBR = '6070'
      AND po.OBSL_REVIEW_DATE >= '2024-04-01'
      AND po.OBSL_REVIEW_DATE <= '2024-04-07'
    GROUP BY 1,2,3,4,5,6,7,8
    LIMIT 10
    """
    
    result = client.query(full_query).result()
    rows = list(result)
    print(f"[SUCCESS] Full query worked! Retrieved {len(rows)} sample rows")
    
    if rows:
        print(f"\nSample data:")
        for i, row in enumerate(rows[:3]):
            print(f"  Row {i+1}: DC={row.DC_NBR}, PO={row.PO_NBR}, Miss Reason={row.MISS_REASON}")
    
    print("\n" + "=" * 80)
    print("SUCCESS! ALL QUERIES WORKED!")
    print("=" * 80)
    print(f"\nYour BigQuery setup is working perfectly!")
    print(f"\nConfiguration to use:")
    print(f"  BQ_PROJECT: wmt-supply-chain-obsl")
    print(f"  BQ_BILLING_PROJECT: {client.project}")
    print(f"  GOOGLE_APPLICATION_CREDENTIALS: {os.getenv('GOOGLE_APPLICATION_CREDENTIALS')}")
    print(f"\nAction Items:")
    print(f"  1. Update .env with the configuration above")
    print(f"  2. Update fetch_gdp_bq.py to use default credentials")
    print(f"  3. Switch DATA_SOURCE=bigquery")
    print(f"  4. Restart server")
    print(f"  5. YOU'RE READY FOR BIGQUERY MODE!")
    
except Exception as e:
    print(f"\n[ERROR] Test failed: {e}")
    import traceback
    traceback.print_exc()
    print(f"\nThis means the console is using a different method.")
    print(f"Can you share:")
    print(f"  1. Which project shows in BigQuery console dropdown?")
    print(f"  2. What query did you run successfully?")

print("\n" + "=" * 80)
