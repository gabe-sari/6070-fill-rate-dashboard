# 🎉 BigQuery Integration Complete!

## What Just Happened?

I've upgraded your RDC Fill Rate Dashboard to support **BigQuery** as a data source! This solves your multi-user deployment challenge by eliminating the need for SSOTOKEN management.

---

## 📦 Files Added/Modified

### ✅ New Files Created

1. **`fetch_gdp_bq.py`** - BigQuery data fetcher
   - Queries `obsl_po_data` + `obsl_rca_data` tables
   - Service account authentication (no expiring tokens!)
   - API-compatible with existing `fetch_gdp.py`

2. **`docs/MULTI_USER_DEPLOYMENT_PLAN.md`** - Complete deployment strategy
   - Explains BigQuery vs GDP API options
   - Step-by-step setup instructions
   - Comparison table for choosing approach

3. **`docs/BIGQUERY_SETUP.md`** - Detailed BQ setup guide
   - AD group request instructions
   - Service account creation walkthrough
   - Troubleshooting section
   - Windows service deployment guide

4. **`docs/CHECK_GDP_SERVICE_ACCOUNT.md`** - GDP API investigation guide
   - How to check if GDP supports service accounts
   - Who to contact
   - Questions to ask

### 🔧 Files Modified

1. **`main.py`**
   - Added `DATA_SOURCE` environment variable routing
   - Updated `/api/fetch-gdp` to support both BQ and GDP API
   - Enhanced `/api/health` endpoint with data source info
   - Improved error messages (403 permissions, missing credentials)

2. **`.env.example`**
   - Added BigQuery configuration section
   - Added `DATA_SOURCE` option
   - Clarified which variables are needed for each mode

3. **`.gitignore`**
   - Added `.secrets/` folder exclusion
   - Added service account JSON patterns
   - Prevents accidental credential commits

---

## 🚀 What You Need To Do Now

### Option A: Use BigQuery (RECOMMENDED)

**Time investment:** ~1 hour one-time setup

**Steps:**
1. **Request BQ access** (15 mins)
   - AD group: `gcp-sc-obsl-read`
   - Submit via ServiceNow
   
2. **Follow setup guide:** [docs/BIGQUERY_SETUP.md](docs/BIGQUERY_SETUP.md)

3. **Configure `.env`:**
   ```env
   DATA_SOURCE=bigquery
   GOOGLE_APPLICATION_CREDENTIALS=.secrets/service-account.json
   BQ_PROJECT=wmt-supply-chain-obsl
   ```

4. **Test it:**
   ```bash
   python fetch_gdp_bq.py --dc 6070 --start 2024-05-01 --end 2024-05-07
   ```

5. **Deploy to server** and share URL with team!

**Result:** 🎊 All 5-10 users can access dashboard without any authentication hassle!

---

### Option B: Keep Using GDP API (Fallback)

If BigQuery access is denied or delayed:

**Steps:**
1. Keep current setup (browser extension + GDP API)
2. `.env` remains:
   ```env
   DATA_SOURCE=gdp
   ```
3. Each user must install browser extension
4. Tokens auto-refresh while browsing GDP

**Result:** ⚠️ Works but requires browser extension per user

---

## 🔍 How It Works

### BigQuery Mode (`DATA_SOURCE=bigquery`)

```
User → Dashboard → fetch_gdp_bq.py → BigQuery Tables
                    (service account)
                    
Tables used:
- obsl_po_data     (timestamps: receiving, putaway, gate-in)
- obsl_rca_data    (miss reasons, categories, items)
```

**Advantages:**
- ✅ No token expiration
- ✅ Service account authentication
- ✅ Multi-user ready (all users share one auth)
- ✅ Faster queries (indexed tables)
- ✅ Walmart-standard authentication pattern

**Data Freshness:** T+1 (daily updates)

---

### GDP API Mode (`DATA_SOURCE=gdp`)

```
User → Dashboard → fetch_gdp.py → GDP GraphQL API
       (browser ext)  (SSOTOKEN)
```

**Advantages:**
- ✅ Real-time data
- ✅ Direct from source
- ✅ No BigQuery access needed

**Disadvantages:**
- ❌ Token expires (30 mins - 2 hours)
- ❌ Each user needs browser extension
- ❌ Slower queries (no indexing)

---

## 🧪 Testing

### Test BigQuery Connection:

```bash
# 1. Set up .env with BigQuery credentials

# 2. Test fetch
python fetch_gdp_bq.py --dc 6070 --start 2024-04-01 --end 2024-04-07

# Expected output:
# ✅ Query complete: X,XXX rows returned
# Summary with miss counts, SLA metrics, etc.
```

### Test Dashboard:

```bash
# 1. Start server
uvicorn main:app --host 0.0.0.0 --port 8001

# 2. Open browser
# http://localhost:8001

# 3. Try fetching data
# - Select date range
# - Click "Fetch from Data Source"
# - Should work without pasting any token!
```

### Check Health Endpoint:

```bash
curl http://localhost:8001/api/health

# BigQuery mode response:
{
  "status": "healthy",
  "data_source": "bigquery",
  "bq_available": true,
  "bq_credentials_set": true,
  "bq_credentials_exist": true,
  "timestamp": "2024-05-07T12:30:00"
}

# GDP mode response:
{
  "status": "healthy",
  "data_source": "gdp",
  "gdp_available": true,
  "gdp_token_configured": true,
  "timestamp": "2024-05-07T12:30:00"
}
```

---

## 📊 Data Mapping

BigQuery tables map to GDP fields like this:

| GDP API Field | BQ `obsl_rca_data` | BQ `obsl_po_data` |
|---------------|-------------------|-------------------|
| `missReason` | `MISS_REASON` | ❌ |
| `missSubReason` | `MISS_SUB_REASON` | ❌ |
| `dcNumber` | `WHSE_NBR` | `DC_NBR` |
| `itemNumber` | `ITEM_NBR` | `prime_xref_item_nbr` |
| `receiving_timestamp` | ❌ | `receiving_timestamp` |
| `del_gate_in_timestamp` | ❌ | `del_gate_in_timestamp` |
| `putaway_ts` | ❌ | `putaway_ts` |

The new `fetch_gdp_bq.py` **joins both tables** to give you complete records!

---

## 🔐 Security Notes

### Service Account Best Practices:

1. **JSON key location:**
   - ✅ Store in `.secrets/service-account.json`
   - ✅ Already excluded from git (`.gitignore`)
   - ❌ NEVER commit to repository
   - ❌ NEVER share publicly

2. **Permissions:**
   - ✅ Service account has `BigQuery Data Viewer` only
   - ✅ Read-only access (can't modify data)
   - ✅ Scoped to `wmt-supply-chain-obsl` project only

3. **Rotation:**
   - Keys don't expire, but rotate annually for security
   - Delete old keys from Google Cloud Console

---

## ❓ FAQ

### Q: Which mode should I use?

**A:** Use **BigQuery** for multi-user deployments. Use **GDP API** for personal use or testing.

### Q: Can I switch between modes?

**A:** Yes! Just change `DATA_SOURCE` in `.env` and restart the app. No code changes needed.

### Q: What if I can't get BigQuery access?

**A:** Use the GDP API mode with browser extension. It works fine, just requires extension install per user.

### Q: Is the data the same in BQ vs GDP?

**A:** Mostly yes, but BQ is T+1 (daily updates) while GDP is real-time. For most use cases, T+1 is fine.

### Q: Can I query BQ directly instead of using the dashboard?

**A:** Yes! Use this query:

```sql
SELECT 
  po.DC_NBR,
  rca.MISS_REASON,
  rca.MISS_SUB_REASON,
  po.receiving_timestamp,
  po.putaway_ts
FROM 
  `wmt-supply-chain-obsl.us_supplychain_obsl_it_tables.obsl_po_data` po
INNER JOIN 
  `wmt-supply-chain-obsl.us_supplychain_obsl_tables.obsl_rca_data` rca
ON 
  po.DC_NBR = rca.WHSE_NBR
  AND CAST(po.OMS_PO_NBR AS STRING) = rca.OMS_PO_NBR
  AND po.prime_xref_item_nbr = rca.ITEM_NBR
WHERE 
  po.DC_NBR = 6070
  AND rca.REVIEW_DATE >= '2024-05-01'
LIMIT 1000;
```

---

## 🐛 Troubleshooting

### Problem: "403 Forbidden" when fetching data

**Solution:**
1. Check AD group approval status
2. Verify service account has correct role
3. Try: `gcloud auth application-default login`

### Problem: "Service account key not found"

**Solution:**
1. Check path in `.env`: `GOOGLE_APPLICATION_CREDENTIALS=.secrets/service-account.json`
2. Verify file exists: `dir .secrets\service-account.json`
3. Make sure path is relative to project root

### Problem: "No rows returned" (but no error)

**Possible causes:**
- Data not loaded yet for that date (BQ updates daily)
- DC number incorrect
- Filters too restrictive

**Test:**
```bash
# Try broader date range
python fetch_gdp_bq.py --dc 6070 --start 2024-04-01 --end 2024-04-30

# Try without filters
python fetch_gdp_bq.py --dc 6070 --start 2024-04-01 --end 2024-04-07
```

---

## 📞 Getting Help

1. **BigQuery access issues:**
   - Reference: [OBSL RCA Docs](https://confluence.walmart.com/display/SUPPLYCH/OBSL+RCA+Consumption+Table)
   - AD group: `gcp-sc-obsl-read`

2. **Service account issues:**
   - Check: [BigQuery Setup Guide](docs/BIGQUERY_SETUP.md)
   - Verify: Google Cloud Console → Service Accounts

3. **Still using GDP API?**
   - Check: Browser extension is installed
   - Verify: Token is syncing (check extension popup)

---

## 🎯 Next Steps

**Right now:**
1. ✅ Read [docs/BIGQUERY_SETUP.md](docs/BIGQUERY_SETUP.md)
2. ✅ Submit AD group request: `gcp-sc-obsl-read`
3. ✅ While waiting, test current GDP API setup

**After BQ access approved:**
1. ✅ Create service account
2. ✅ Download JSON key
3. ✅ Configure `.env`
4. ✅ Test with `fetch_gdp_bq.py`
5. ✅ Deploy to server PC
6. ✅ Share with your 5-10 users!

---

## 🐶 Summary

**What I built:**
- ✅ BigQuery integration (parallel to GDP API)
- ✅ Service account authentication
- ✅ Automatic table joins (PO data + RCA data)
- ✅ Complete setup documentation
- ✅ Troubleshooting guides

**What you get:**
- ✅ Multi-user deployment without token hell
- ✅ Choice between BQ (production) or GDP (dev/testing)
- ✅ Same dashboard, two data sources
- ✅ Easy switch via `.env` variable

**Time to production:**
- AD group approval: 1-2 business days
- Setup: ~1 hour
- Deployment: ~30 mins

**Total:** You'll be live with 5-10 users in less than a week! 🚀

---

Let me know once you submit the AD group request and I can help with the service account setup! 🐶
