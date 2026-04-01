# RDC Fill Rate — Token Sync Browser Extension

This tiny Chrome/Edge extension automatically keeps your **RDC Fill Rate Dashboard**
SSOTOKEN fresh. Once installed, you just need to have `gdp.walmart.com` open
in any browser tab — zero manual steps.

---

## How it works

```
gdp.walmart.com (any tab)
        │
        │  Your browser sends ssotoken on every API request
        │
   Extension background.js
        │  Intercepts the header silently
        │  POSTs {token} to localhost
        ↓
  localhost:8001/api/update-token
        │  Stores it in memory as _live_token
        │  Takes priority over .env value
        ↓
  Your next GDP Fetch — uses the fresh token automatically
```

---

## Installation (one-time, 2 minutes)

### Chrome
1. Open Chrome and go to `chrome://extensions`
2. Toggle **Developer mode** ON (top-right switch)
3. Click **Load unpacked**
4. Navigate to this folder (`browser-extension/`) and click **Select Folder**
5. You’ll see **RDC Fill Rate — Token Sync** appear with the blue paw icon

### Edge
1. Open Edge and go to `edge://extensions`
2. Toggle **Developer mode** ON (left sidebar)
3. Click **Load unpacked**
4. Navigate to this folder (`browser-extension/`) and click **Select Folder**

---

## Verify it’s working

1. Click the extension icon in your toolbar — you’ll see the popup
2. Navigate to `gdp.walmart.com` in any tab (or just refresh it)
3. The popup should show **✅ Connected** and **⚡ Fresh** within seconds
4. Go fetch data from the dashboard — no token pasting needed!

---

## Extension popup explained

| Indicator | Meaning |
|---|---|
| ✅ Connected | Dashboard is running at localhost:8001 |
| ❌ Offline | Dashboard isn’t running — start it first |
| ⚡ Fresh | Token synced in the last 10 minutes |
| ⚠ Aging | Token is older than 10 min — just visit GDP to refresh |
| Waiting… | No token seen yet — visit gdp.walmart.com to trigger a sync |

---

## Troubleshooting

**Popup shows ❌ Offline**
- Make sure `python main.py` or `uvicorn` is running first
- The dashboard must be on port 8000

**Token never syncs**
- Visit `gdp.walmart.com` directly (not just any Walmart site)
- The extension watches `api.obsl.walmart.com` requests specifically
- Check `chrome://extensions` → RDC Token Sync → **Inspect views: service worker** for errors

**After a Windows restart**
- Extensions stay installed but Developer Mode may show a warning banner
  ("Developer mode extensions have been disabled") — just click **Keep** or re-enable

---

## Privacy note

This extension **never stores your full token** — it immediately forwards the live
session token that your browser is already sending to Walmart’s own API, then
only keeps a truncated preview (`first20chars...`) in local storage for the popup.
All communication stays on `localhost`.
