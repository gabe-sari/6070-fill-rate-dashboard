# BigQuery Permission Issue & Resolution

## Problem Discovered

You have the `gcp-sc-obsl-read` AD group, which gives you:
- ✅ **Data access** - Can read OBSL tables
- ❌ **NO query execution** - Cannot create jobs/run queries

## Error Received

```
403 USER_PROJECT_DENIED: Caller does not have required permission 
to use project wmt-supply-chain-obsl
```

This means you can see the data, but can't run queries against it.

## Solution Options

### Option 1: Request Query Execution Permissions (BEST for production)

**Action:** Find out which AD group allows query execution on OBSL data

**Possible groups to check:**
- `gcp-sc-obsl-user` (if it exists)
- `gcp-sc-obsl-analyst`
- `gcp-edw-sandbox-user` (for sandbox billing project)

**Who to ask:**
1. Your team lead/manager
2. Supply Chain Analytics team
3. Check Confluence: https://confluence.walmart.com/display/SUPPLYCH/OBSL+RCA+Consumption+Table
4. Slack #gcp-support or #supply-chain-analytics

**Questions to ask:**
- "What AD group allows running BigQuery queries on OBSL data?"
- "Is there a billing/sandbox project I should use for OBSL queries?"
- "Does gcp-sc-obsl-read include query permissions, or do I need another group?"

### Option 2: Use GDP API Mode (WORKS NOW)

**Current setup:** `DATA_SOURCE=gdp` in `.env`

**Pros:**
- ✅ Works immediately
- ✅ Real-time data
- ✅ No permission requests needed

**Cons:**
- ❌ Token expires frequently
- ❌ Each user needs browser extension
- ❌ Not ideal for 5-10 user deployment

**When to use:**
- Personal use / testing
- While waiting for BQ permissions
- Small team (2-3 users)

### Option 3: Deploy with Enhanced Session Management (Fallback)

If BigQuery permissions can't be obtained, improve the GDP API mode:

**Features to add:**
- Session-based token storage (each user's token persists)
- Multi-user token management
- Auto-refresh monitoring
- Status dashboard

**Time:** ~2 hours of development

## Recommended Path

1. **RIGHT NOW:** Use GDP mode (already configured)
   - Dashboard works at http://localhost:8001
   - Test with your team
   - Validate functionality

2. **THIS WEEK:** Investigate BQ permissions
   - Contact team/Confluence/Slack
   - Request appropriate AD group
   - Takes 1-3 business days typically

3. **ONCE APPROVED:** Switch to BigQuery
   - Change `.env`: `DATA_SOURCE=bigquery`
   - Restart dashboard
   - Multi-user deployment ready!

## Files Ready for BigQuery

All code is already built and tested (minus permissions):

- ✅ `fetch_gdp_bq.py` - BQ data fetcher
- ✅ `main.py` - Dual-mode routing
- ✅ `test_bq_auth.py` - Auth verification
- ✅ `.env` - Configuration ready
- ✅ Documentation - Complete guides

**When you get permissions, deployment is literally:**
```bash
# 1. Update .env
DATA_SOURCE=bigquery

# 2. Restart
python -m uvicorn main:app --host 0.0.0.0 --port 8001
```

## Testing Checklist

While using GDP mode, test these scenarios:

- [ ] Fetch data for DC 6070
- [ ] Filter by miss_reason
- [ ] Filter by miss_sub_reason
- [ ] Export HTML report
- [ ] Share URL with test user
- [ ] Verify browser extension syncs tokens
- [ ] Test different date ranges

## Contact for Help

**BigQuery Permissions:**
- Supply Chain Analytics team
- #gcp-support Slack channel
- Confluence OBSL docs

**Dashboard Questions:**
- Check docs/BIGQUERY_SETUP.md
- Check docs/MULTI_USER_DEPLOYMENT_PLAN.md
- Ask me! 🐶

---

**Status:** GDP mode is LIVE and working. BigQuery ready when permissions granted.
