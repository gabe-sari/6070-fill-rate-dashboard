# 06 — Browser Extension

## Overview

The RDC Fill Rate Dashboard includes a companion **Microsoft Edge extension**
that automatically keeps the user's GDP session token synchronized with the
dashboard. Without it, users would need to manually copy-paste their token
from the GDP portal each session.

## How It Works

1. User browses `gdp.walmart.com` as normal
2. The extension's content script is injected into the GDP page
3. The script intercepts outbound `fetch()` API calls made by the GDP page
4. When it sees a request containing a `ssotoken` header, it captures the value
5. The value is silently POSTed to the dashboard server at `/api/update-token`
6. The dashboard now has a live token and can fetch data on the user's behalf
7. Token is refreshed automatically on every new GDP page load

```
GDP Page (gdp.walmart.com)
  └── content.js intercepts fetch() calls
        └── Finds ssotoken header
              └── Sends to background.js via postMessage
                    └── background.js POSTs to dashboard /api/update-token
```

## Extension Details

| Property | Value |
|---|---|
| Manifest Version | 3 (MV3) |
| Supported Browsers | Microsoft Edge, Google Chrome |
| Permissions Required | `storage` (for sync status), `scripting` |
| Host Permissions | `gdp.walmart.com`, `api.obsl.walmart.com`, `[dashboard-url]` |
| Data Sent | SSOTOKEN value + timestamp only |
| Data Stored | Last token preview (20 chars) + sync timestamp in local storage |

## What the Extension Does NOT Do

- Does not read page content, DOM text, or user input fields
- Does not access any site other than `gdp.walmart.com`
- Does not send data to any external service
- Does not store the full token persistently (only a 20-char preview)
- Does not modify GDP page behavior in any way

## Source Code Location

Full source code is available for review:
```
browser-extension/
  manifest.json     — Extension configuration & permissions declaration
  background.js     — Service worker: receives token, POSTs to dashboard
  content.js        — Injected into GDP page: intercepts fetch calls
  popup.html        — Extension popup UI
  popup.js          — Popup logic: shows sync status, manual paste fallback
  icons/            — Extension icons
```

## Distribution Options

### Option A — Group Policy (Recommended for org-wide rollout)
Microsoft Edge supports force-installing extensions via Windows Group Policy
or Microsoft Intune without requiring users to visit the Edge Add-ons store.

Required GPO setting:
- Policy: `ExtensionInstallForcelist`
- Value: Path to the extension folder on a shared network drive
- Reference: [Microsoft Edge Extension Policy Docs](https://learn.microsoft.com/en-us/deployedge/microsoft-edge-manage-extensions-ref-guide)

### Option B — Manual Install (Current method)
1. User opens `edge://extensions`
2. Enables Developer Mode
3. Clicks "Load unpacked" → selects the `browser-extension/` folder
4. Extension is active immediately

### Option C — Internal Edge Add-ons Store
If Walmart operates an internal Edge Add-ons store, the extension can be
packaged and submitted for internal distribution. Contact your M365/IT team.

## Configuration for Shared Server Deployment

When moving from local use to a shared server, the extension needs one
configuration change — the dashboard URL changes from `localhost:8001`
to the shared server address.

Files to update (2 lines total):
```javascript
// background.js — line 13
const DASHBOARD_URL = 'http://[NEW-SERVER-URL]/api/update-token';

// popup.js — line 10
const DASHBOARD_STATUS_URL = 'http://[NEW-SERVER-URL]/api/token-status';
```

This change takes effect after users reload the extension.