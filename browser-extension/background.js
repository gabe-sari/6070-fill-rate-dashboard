/**
 * background.js (MV3 service worker)
 *
 * Receives SSOTOKEN_FOUND messages from content.js (injected into
 * gdp.walmart.com) and forwards the token to the local dashboard.
 *
 * Content-script approach is used instead of webRequest because:
 *  - MV3 service workers are killed when idle, breaking webRequest listeners
 *  - Content scripts persist in the page and capture the token at the source
 *  - Works reliably in both Chrome and Edge
 */

const DASHBOARD_URL = 'http://localhost:8001/api/update-token';
const DEBOUNCE_MS   = 5_000;

let lastToken    = null;
let lastSyncedAt = null;

// ── Receive token from content script ────────────────────────────────────────
chrome.runtime.onMessage.addListener((msg, sender) => {
  if (msg.type !== 'SSOTOKEN_FOUND' || !msg.token) return;

  const token = msg.token.trim();
  const now   = Date.now();

  // Debounce — skip if same token pushed recently
  if (token === lastToken && lastSyncedAt && (now - lastSyncedAt) < DEBOUNCE_MS) {
    return;
  }

  lastToken    = token;
  lastSyncedAt = now;

  pushToken(token, msg.synced_at || new Date().toISOString());
});

// ── Push token to the dashboard ───────────────────────────────────────────────
function pushToken(token, synced_at) {
  fetch(DASHBOARD_URL, {
    method:  'POST',
    headers: { 'Content-Type': 'application/json' },
    body:    JSON.stringify({ token, synced_at }),
  })
  .then(r => {
    chrome.storage.local.set({
      last_token_preview:  token.slice(0, 20) + '\u2026',
      last_synced_at:      synced_at,
      dashboard_reachable: r.ok,
    });
    if (r.ok) {
      console.log('[RDC Token Sync] Token pushed OK.');
    } else {
      console.warn('[RDC Token Sync] Dashboard returned', r.status);
    }
  })
  .catch(err => {
    chrome.storage.local.set({ dashboard_reachable: false });
    console.warn('[RDC Token Sync] Dashboard unreachable:', err.message);
  });
}