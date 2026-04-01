/**
 * RDC Fill Rate Dashboard — Token Sync Extension
 * background.js (MV3 service worker)
 *
 * Watches outbound requests to api.obsl.walmart.com,
 * grabs the ssotoken request header, and silently POSTs
 * it to the local dashboard at localhost:8000/api/update-token.
 *
 * No credentials are stored — we only forward the live session
 * token that the browser is already sending to Walmart's own API.
 */

const DASHBOARD_URL  = 'http://localhost:8001/api/update-token';
const WATCH_URL      = 'https://api.obsl.walmart.com/*';
const TOKEN_HEADER   = 'ssotoken';
const DEBOUNCE_MS    = 5_000;  // only push if token changed or 5 s passed

let lastToken    = null;
let lastSyncedAt = null;

// ── Intercept outbound requests and extract the ssotoken header ───────────────
chrome.webRequest.onBeforeSendHeaders.addListener(
  (details) => {
    const headers = details.requestHeaders || [];
    const found   = headers.find(h => h.name.toLowerCase() === TOKEN_HEADER);
    if (!found || !found.value) return;

    const token = found.value.trim();
    const now   = Date.now();

    // Skip if same token and we synced recently
    if (token === lastToken && lastSyncedAt && (now - lastSyncedAt) < DEBOUNCE_MS) {
      return;
    }

    lastToken    = token;
    lastSyncedAt = now;

    pushToken(token, now);
  },
  { urls: [WATCH_URL] },
  ['requestHeaders', 'extraHeaders']  // extraHeaders required in MV3 to see custom headers like ssotoken
);

// ── Push token to the dashboard ───────────────────────────────────────────────
function pushToken(token, timestamp) {
  fetch(DASHBOARD_URL, {
    method:  'POST',
    headers: { 'Content-Type': 'application/json' },
    body:    JSON.stringify({ token, synced_at: new Date(timestamp).toISOString() }),
  })
  .then(r => {
    const ok = r.ok;
    chrome.storage.local.set({
      last_token_preview: token.slice(0, 20) + '…',
      last_synced_at:     new Date(timestamp).toISOString(),
      dashboard_reachable: ok,
    });
    if (ok) {
      console.log('[RDC Token Sync] Token pushed successfully.');
    } else {
      console.warn('[RDC Token Sync] Dashboard returned', r.status);
    }
  })
  .catch(err => {
    // Dashboard not running — store the failure so the popup can show it
    chrome.storage.local.set({ dashboard_reachable: false });
    console.warn('[RDC Token Sync] Dashboard unreachable:', err.message);
  });
}
