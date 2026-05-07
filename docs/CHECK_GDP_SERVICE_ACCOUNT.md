# How to Check if GDP Supports Service Accounts

## 🔍 Where to Look

### 1. GDP Documentation
- Check **gdp.walmart.com** → Help/Docs section
- Look for: "API Access", "Service Accounts", "Automation", "OAuth", "API Keys"
- Search terms: `service account`, `client credentials`, `API key`, `automation`

### 2. Contact GDP Team
- **Slack**: Search for #gdp-support or #global-data-platform
- **Teams**: Look for "GDP Support" or "OBSL API Support" channels
- Ask: "Does GDP API support service accounts or client credentials for automated access?"

### 3. Check API Response Headers
When you make a GDP API call, look at the response headers for:
- `WWW-Authenticate` header might mention OAuth scopes
- Check if there's a `/token` or `/oauth` endpoint

### 4. Try BigQuery Alternative
GDP data might be available in BigQuery tables. Check:
```sql
-- Look for GDP tables in BigQuery
SELECT table_name 
FROM `walmart-api-prod.INFORMATION_SCHEMA.TABLES` 
WHERE table_name LIKE '%obsl%' 
   OR table_name LIKE '%fillrate%'
   OR table_name LIKE '%missed_cases%'
LIMIT 20;
```

## 📋 Questions to Ask GDP Team

1. **"Does the GDP API support service account authentication?"**
   - If yes: How do we request one? Is there an AD group?

2. **"Is there an OAuth 2.0 client credentials flow available?"**
   - If yes: What's the token endpoint and required scopes?

3. **"Can we get a non-expiring or long-lived API key?"**
   - If yes: What's the process?

4. **"Is the operationsMissedCases data available in BigQuery?"**
   - If yes: What project/dataset/table?

## 🎯 If Service Accounts Exist

You'd likely need to:
1. Request access via an AD group (e.g., `GDP-API-Service-Account-Users`)
2. Generate credentials (client ID + secret)
3. Update the app to use OAuth client credentials flow instead of ssotoken

---

**Next Step:** Reach out to GDP team and report back! 🐶
