# RDC Fill Rate — Token Sync Browser Extension

This tiny Chrome/Edge extension automatically keeps **two** things fresh:

1. **GDP SSOTOKEN** — captured from request headers on `gdp.walmart.com`
2. **AIS Trailer Cookie** — reads the `rack.session` cookie from `lookersc.walmart.com`
   via the privileged Chrome Cookies API (works even though it's HttpOnly)

Once installed, just have the right tabs open — zero manual steps.

---

## How it works

```
gdp.walmart.com (any tab)          gdp.walmart.com/supply-chain-ais
        │                                     │
  fetch/XHR interception             Looker iframe loads
  captures ssotoken header           sets rack.session cookie on
        │                            lookersc.walmart.com
        │                                     │
        └──────────────────┬──────────────────┘
                           │
              Extension background.js
                           │
         chrome.cookies.get("rack.session")
         + ssotoken from intercepted headers
                           │
               POSTs to localhost:8001
                    /api/update-token          ← GDP
                    /api/update-looker-session ← AIS
                           │
              Dashboard uses both automatically
```

---

## Installation (one-time, 2 minutes)

### Edge (recommended at Walmart)
1. Go to `edge://extensions`
2. Toggle **Developer mode** ON (left sidebar)
3. Click **Load unpacked**
4. Select this `browser-extension/` folder
5. You'll see **RDC Fill Rate — Token Sync** with the blue paw icon

### Chrome
1. Go to `chrome://extensions`
2. Toggle **Developer mode** ON (top-right)
3. Click **Load unpacked**
4. Select this `browser-extension/` folder
5. You'll see **RDC Fill Rate — Token Sync** with the blue paw icon

> **Reloading after updates:** Edge → `edge://extensions` → ↺ Reload. Chrome → `chrome://extensions` → ↺ Reload.

---

## Verify it's working

### GDP Token (SSOTOKEN)
1. Click the extension icon in the toolbar
2. Visit `gdp.walmart.com` in any tab
3. Popup → **GDP SSOTOKEN** card → should show **⚡ Fresh** within seconds

### AIS Trailer Cookie
1. Visit `gdp.walmart.com/supply-chain-ais`
2. Wait ~5 seconds (Looker iframe needs to fully load)
3. Popup → **🚛 AIS Trailer Cookie** card → should show **✅ Synced**
4. OR click **🔄 Sync Trailer Cookie Now** in the popup to force it immediately

---

## Extension popup explained

### GDP Token row
| Badge | Meaning |
|---|---|
| ✅ Connected | Dashboard is running at localhost:8001 |
| ❌ Offline | Dashboard isn't running — start it first |
| ⚡ Fresh | Token synced within the last 10 min |
| ⚠ Aging | Token older than 10 min — just visit GDP to refresh |
| Waiting… | No token yet — visit gdp.walmart.com |

### AIS Trailer Cookie row
| Badge | Meaning |
|---|---|
| ✅ Synced | rack.session saved to dashboard (<1 hr old) |
| ⚠ Aging | Cookie saved but >1 hr ago — visit supply-chain-ais to refresh |
| Not synced | Haven't visited supply-chain-ais yet |

---

## Troubleshooting

**AIS badge shows "Not synced"**
- Visit `gdp.walmart.com/supply-chain-ais` and wait 5 seconds for Looker to load
- Then click **🔄 Sync Trailer Cookie Now** in the popup
- If still not working: open `chrome://extensions` → RDC Token Sync →
  **Inspect views: service worker** and look for cookie errors

**Popup shows ❌ Offline**
- Make sure the dashboard server is running (`uvicorn main:app --port 8001`)

**GDP Token never syncs**
- Visit `gdp.walmart.com` directly (the extension watches `api.obsl.walmart.com`)
- Check the service worker console for errors

**After a Windows restart**
- Extensions stay installed; Developer Mode may show a warning — click **Keep**

---

## Why can the extension read HttpOnly cookies?

Normal web JavaScript *cannot* read `HttpOnly` cookies — that's the whole point
of the flag. But Chrome **extensions** with the `cookies` permission are a
privileged runtime that operates above the page JS sandbox, so
`chrome.cookies.get()` in the **background service worker** can read them just
fine. The cookie never goes anywhere except `localhost:8001`.

---

## Privacy note

This extension **never stores your full token or cookie**. It immediately
forwards the live session values your browser is already using for Walmart's
own APIs, and only keeps a truncated preview in local storage for the popup.
All communication stays on `localhost`.

---

## Files

| File | Purpose |
|---|---|
| `manifest.json` | Extension config — permissions, host rules, version |
| `background.js` | Service worker: receives tokens, reads AIS cookie, pushes to dashboard |
| `content.js` | Injected into GDP pages: intercepts fetch/XHR, triggers AIS cookie check |
| `popup.html` | Extension popup UI |
| `popup.js` | Popup logic: status display, Sync Now button |
