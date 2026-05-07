# Multi-User Deployment Plan 🚀

## Problem
Current setup requires users to manually paste SSOTOKEN that expires frequently. Need a solution for 5-10 users on a standalone PC server.

## ✅ RECOMMENDED SOLUTION: Switch to BigQuery

### Why BigQuery is Better:
- ✅ **Service account authentication** (no expiring tokens!)
- ✅ **All the data you need** (OBSL PO data + RCA data with timestamps & miss reasons)
- ✅ **Multi-user ready** (server uses one service account, no per-user auth)
- ✅ **Faster & more reliable** (indexed, production-grade tables)
- ✅ **Standard Walmart access pattern** (AD group request)

### Data Availability Check:
- ✅ `obsl_po_data` table has: receiving_timestamp, del_gate_in_timestamp, putaway_ts
- ✅ `obsl_rca_data` table has: miss_reason, miss_sub_reason, item, DC, PO
- ✅ Tables can be joined on: OMS_PO_NBR + ITEM_NBR + DC_NBR

---

## 📋 Action Steps

### Step 1: Request BigQuery Access (15 minutes)
1. Go to **ServiceNow** or your access request portal
2. Request AD group: **`gcp-sc-obsl-read`**
3. Justification: "Need to access OBSL fill rate data for RDC operations dashboard"
4. Approval should be quick (standard read-only group)

**Reference:** [OBSL RCA Consumption Table Docs](https://confluence.walmart.com/display/SUPPLYCH/OBSL+RCA+Consumption+Table)

### Step 2: Set Up Service Account (30 minutes)
Once you have BQ access:

1. **Create a service account:**
   ```bash
   # In Google Cloud Console for wmt-supply-chain-obsl project
   # IAM > Service Accounts > Create Service Account
   # Name: rdc-fillrate-dashboard-sa
   # Role: BigQuery Data Viewer
   ```

2. **Download JSON key:**
   - Save to `rdc-fillrate-dashboard/.secrets/service-account.json`
   - **NEVER commit this to git!** (already in .gitignore)

3. **Update .env:**
   ```env
   # Remove/comment out GDP token
   # SSOTOKEN=...

   # Add BQ credentials
   GOOGLE_APPLICATION_CREDENTIALS=.secrets/service-account.json
   BQ_PROJECT=wmt-supply-chain-obsl
   DATA_SOURCE=bigquery  # or 'gdp' to keep using GDP API
   ```

### Step 3: Test BQ Integration (10 minutes)
```bash
# Test query
python fetch_gdp_bq.py --dc 6070 --start 2024-05-01 --end 2024-05-07
```

If successful, you'll see data without any token prompts! 🎉

### Step 4: Deploy to Server PC (1 hour)
1. **Install dependencies:**
   ```bash
   uv pip install google-cloud-bigquery --index-url https://pypi.ci.artifacts.walmart.com/artifactory/api/pypi/external-pypi/simple --allow-insecure-host pypi.ci.artifacts.walmart.com
   ```

2. **Copy files to server:**
   - app folder (main.py, services/, models/, templates/)
   - .env file (with BQ credentials)
   - service account JSON key

3. **Run as background service:**
   ```bash
   # Windows - run in background
   start /B uvicorn main:app --host 0.0.0.0 --port 8001

   # Or use NSSM to install as Windows service
   nssm install RDCFillRate "C:\path\to\uvicorn" "main:app --host 0.0.0.0 --port 8001"
   ```

4. **Share URL with users:**
   ```
   http://YOUR_PC_IP:8001
   ```

Users can now access the dashboard **without any token management!** 🎊

---

## 🔄 Fallback Option: Enhanced Session Auth (if BQ access is denied)

If you can't get BigQuery access, we can improve the current GDP API approach:

### Improvements to Browser Extension Approach:
1. **Session-based auth** - each user's token stored in server session
2. **Auto-refresh detection** - extension keeps token fresh
3. **Multi-token management** - server tracks which user's token to use
4. **Status dashboard** - show which users are authenticated

**Implementation:** I can add this if BQ doesn't work out.

---

## 📊 Comparison

| Approach | Setup Time | User Friction | Reliability | Multi-User |
|----------|------------|---------------|-------------|------------|
| **BigQuery (Recommended)** | 1 hour (one-time) | ✅ Zero | ✅ 99.9% | ✅ Perfect |
| Browser Extension + Session | 30 mins | ⚠️ Install extension | ⚠️ Token expires | ⚠️ Each user needs extension |
| Manual Token Paste | 0 mins | ❌ High | ❌ Poor | ❌ Not scalable |

---

## 🐶 Next Steps

**RIGHT NOW:**
1. Request AD group **`gcp-sc-obsl-read`** in ServiceNow
2. While waiting for approval, I'll build the BQ integration

**Questions?**
- Can't get BQ access? → We'll implement enhanced session auth
- Need help with service account? → I'll walk you through it
- Want to test BQ query manually? → Open BigQuery console at console.cloud.google.com

Let me know once you submit the access request and I'll build the BQ fetcher! 🚀
