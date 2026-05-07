# BigQuery Setup Guide 🚀

## Quick Start (5 steps, ~1 hour)

### Step 1: Request BigQuery Access (15 mins)

1. **Open ServiceNow** or your access request portal
2. **Request AD group:** `gcp-sc-obsl-read`
3. **Justification:** "Need OBSL RCA data for RDC Fill Rate dashboard"
4. **Submit** and wait for approval (usually 1-2 business days)

**Reference Docs:** [OBSL RCA Consumption Table](https://confluence.walmart.com/display/SUPPLYCH/OBSL+RCA+Consumption+Table)

---

### Step 2: Create Service Account (20 mins)

Once you have BQ access:

1. **Open Google Cloud Console:** https://console.cloud.google.com
2. **Select project:** `wmt-supply-chain-obsl`
3. **Go to:** IAM & Admin → Service Accounts
4. **Click:** Create Service Account

**Service Account Details:**
- **Name:** `rdc-fillrate-dashboard-sa`
- **Description:** "Service account for RDC Fill Rate Dashboard (read-only access to OBSL tables)"
- **Rolerole:** BigQuery Data Viewer

5. **Click:** Create and Continue
6. **Skip:** Grant users access (optional step)
7. **Click:** Done

---

### Step 3: Download JSON Key (5 mins)

1. **Find your service account** in the list
2. **Click the email** to open details
3. **Go to:** Keys tab
4. **Click:** Add Key → Create new key
5. **Format:** JSON
6. **Click:** Create (file downloads automatically)

7. **Save the file:**
   ```bash
   # Create .secrets folder in project root
   mkdir .secrets
   
   # Move downloaded key
   move Downloads\wmt-supply-chain-obsl-*.json .secrets\service-account.json
   ```

8. **Secure it:**
   - ✅ `.secrets/` is already in `.gitignore`
   - ❌ **NEVER** commit this file to git
   - ❌ **NEVER** share it publicly

---

### Step 4: Configure .env (5 mins)

1. **Copy example config:**
   ```bash
   cp .env.example .env
   ```

2. **Edit `.env` file:**
   ```env
   # Set data source to BigQuery
   DATA_SOURCE=bigquery
   
   # Point to your service account key
   GOOGLE_APPLICATION_CREDENTIALS=.secrets/service-account.json
   
   # BigQuery project (don't change unless tables moved)
   BQ_PROJECT=wmt-supply-chain-obsl
   
   # Default DC
   DC_NUMBER=6070
   ```

3. **Save** and close

---

### Step 5: Test It! (10 mins)

1. **Install dependencies** (if not already):
   ```bash
   uv pip install -r requirements.txt --index-url https://pypi.ci.artifacts.walmart.com/artifactory/api/pypi/external-pypi/simple --allow-insecure-host pypi.ci.artifacts.walmart.com
   ```

2. **Test BigQuery connection:**
   ```bash
   python fetch_gdp_bq.py --dc 6070 --start 2024-05-01 --end 2024-05-07
   ```

   **Expected output:**
   ```
   BigQuery fetch: DC 6070  |  2024-05-01 -> 2024-05-07
   ======================================================================
   Executing query...
   Tables: wmt-supply-chain-obsl.us_supplychain_obsl_it_tables.obsl_po_data
           wmt-supply-chain-obsl.us_supplychain_obsl_tables.obsl_rca_data
   
   ✅ Query complete: 1,234 rows returned
   
   ======================================================================
   SUMMARY
   ======================================================================
     Total Exception Records : 1,234
     OBSL Miss Units         : 5,678
     ...
   ```

3. **Start the dashboard:**
   ```bash
   uvicorn main:app --host 0.0.0.0 --port 8001 --reload
   ```

4. **Open browser:**
   ```
   http://localhost:8001
   ```

5. **Try fetching data:**
   - Select date range
   - Click "Fetch from Data Source"
   - No token required! 🎉

---

## Troubleshooting

### ❌ Error: "403 Forbidden"

**Problem:** You don't have BQ access yet

**Fix:**
1. Check if AD group request was approved
2. Make sure you're logged in with correct Walmart account
3. Try: `gcloud auth application-default login` (if using local auth)

---

### ❌ Error: "Service account key not found"

**Problem:** Path to JSON key is wrong

**Fix:**
1. Check `.env` file: `GOOGLE_APPLICATION_CREDENTIALS=.secrets/service-account.json`
2. Verify file exists: `dir .secrets\service-account.json`
3. Make sure path is relative to project root

---

### ❌ Error: "No module named 'google.cloud.bigquery'"

**Problem:** BigQuery library not installed

**Fix:**
```bash
uv pip install google-cloud-bigquery db-dtypes --index-url https://pypi.ci.artifacts.walmart.com/artifactory/api/pypi/external-pypi/simple --allow-insecure-host pypi.ci.artifacts.walmart.com
```

---

### ✅ No records returned (but no errors)

**Possible reasons:**
- Data hasn't loaded for that date range yet (BQ tables update daily)
- DC number typo
- Filters too restrictive

**Test query manually:**
```sql
SELECT COUNT(*) 
FROM `wmt-supply-chain-obsl.us_supplychain_obsl_tables.obsl_rca_data`
WHERE WHSE_NBR = 6070
  AND REVIEW_DATE >= '2024-05-01'
  AND REVIEW_DATE <= '2024-05-07';
```

Run this in BigQuery console to verify data exists.

---

## Deployment to Server PC

### Windows Service Setup

1. **Install NSSM** (Non-Sucking Service Manager):
   ```powershell
   # Download from: https://nssm.cc/download
   # Or via scoop:
   scoop install nssm
   ```

2. **Install as Windows Service:**
   ```powershell
   # Navigate to project directory
   cd C:\path\to\rdc-fillrate-dashboard

   # Install service
   nssm install RDCFillRate "C:\path\to\uvicorn.exe" "main:app --host 0.0.0.0 --port 8001"

   # Set working directory
   nssm set RDCFillRate AppDirectory "C:\path\to\rdc-fillrate-dashboard"

   # Set environment file
   nssm set RDCFillRate AppEnvironmentExtra "PYTHONPATH=C:\path\to\rdc-fillrate-dashboard"

   # Start service
   nssm start RDCFillRate
   ```

3. **Verify it's running:**
   ```powershell
   # Check service status
   nssm status RDCFillRate

   # View logs
   nssm set RDCFillRate AppStdout "C:\path\to\logs\output.log"
   nssm set RDCFillRate AppStderr "C:\path\to\logs\error.log"
   ```

4. **Share with users:**
   - Find your PC's IP: `ipconfig`
   - Share URL: `http://YOUR_PC_IP:8001`
   - Users can bookmark it (no extension needed!)

---

## Comparison: BQ vs GDP API

| Feature | BigQuery | GDP API |
|---------|----------|---------|
| **Auth** | Service account (no expiration) | SSOTOKEN (expires hourly) |
| **Multi-user** | ✅ Perfect | ⚠️ Each user needs extension |
| **Setup time** | 1 hour (one-time) | 5 mins per user |
| **Reliability** | ✅ 99.9% uptime | ⚠️ Depends on GDP availability |
| **Data freshness** | Daily (T+1) | Real-time |
| **Performance** | ✅ Fast (indexed) | ⚠️ Can be slow |
| **Offline mode** | ❌ Needs VPN | ❌ Needs VPN |

**Recommendation:** Use BigQuery for production deployments serving multiple users.

---

## Next Steps

- ✅ Test with different DCs (6040, 6015, etc.)
- ✅ Try different miss_reason filters
- ✅ Export reports as HTML
- ✅ Share dashboard URL with team

**Questions?** Check the [main deployment plan](MULTI_USER_DEPLOYMENT_PLAN.md) or create an issue.

🐶 Happy dashboarding!
