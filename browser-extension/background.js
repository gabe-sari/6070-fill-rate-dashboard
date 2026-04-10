/**
 * background.js (MV3 service worker)
 *
 * Two jobs:
 *  1. SSOTOKEN sync  — receives SSOTOKEN_FOUND from content.js (injected into
 *                      gdp.walmart.com) and POSTs to /api/update-token.
 *
 *  2. AIS cookie sync — reads the rack.session cookie from lookersc.walmart.com
 *                       using the privileged chrome.cookies API (HttpOnly, so
 *                       page JS can't touch it) and POSTs to /api/update-looker-session.
 *                       Triggered by content.js messages or the popup "Sync Now" button.
 */

const DASHBOARD_TOKEN_URL  = 'http://localhost:8001/api/update-token';
const DASHBOARD_AIS_URL    = 'http://localhost:8001/api/update-looker-session';
const LOOKER_ORIGIN        = 'https://lookersc.walmart.com';
const LOOKER_COOKIE_NAME   = 'rack.session';
const DEBOUNCE_MS          = 5_000;
const AIS_DEBOUNCE_MS      = 30_000;  // cookie changes less often than the token

let lastToken     = null;
let lastSyncedAt  = null;
let lastAISSess   = null;
let lastAISSyncAt = null;

// ─────────────────────────────────────────────────────────────────────────────
// 1. SSOTOKEN — receive from content script, push to dashboard
// ─────────────────────────────────────────────────────────────────────────────
chrome.runtime.onMessage.addListener((msg, sender, sendResponse) => {
  // GDP SSOTOKEN
  if (msg.type === 'SSOTOKEN_FOUND' && msg.token) {
    const token = msg.token.trim();
    const now   = Date.now();
    if (token === lastToken && lastSyncedAt && (now - lastSyncedAt) < DEBOUNCE_MS) return;
    lastToken    = token;
    lastSyncedAt = now;
    pushToken(token, msg.synced_at || new Date().toISOString());
  }

  // Content script asking us to grab the AIS cookie (triggered on GDP page load)
  if (msg.type === 'CHECK_AIS_COOKIE') {
    readAndPushAISCookie(/*force=*/false);
  }

  // Popup "Sync Now" button — always force-push even if same value
  if (msg.type === 'SYNC_AIS_COOKIE_NOW') {
    readAndPushAISCookie(/*force=*/true).then(result => {
      try { sendResponse(result); } catch(_) {}
    });
    return true; // keep channel open for async sendResponse
  }
});

// ─────────────────────────────────────────────────────────────────────────────
// 2. AIS rack.session — read with chrome.cookies API, push to dashboard
// ─────────────────────────────────────────────────────────────────────────────
async function readAndPushAISCookie(force = false) {
  let cookie;
  try {
    cookie = await chrome.cookies.get({ url: LOOKER_ORIGIN, name: LOOKER_COOKIE_NAME });
  } catch (err) {
    console.warn('[RDC AIS Sync] cookies.get failed:', err.message);
    return { ok: false, error: err.message };
  }

  if (!cookie || !cookie.value) {
    console.log('[RDC AIS Sync] rack.session not found — user may not have visited supply-chain-ais yet.');
    return { ok: false, error: 'Cookie not found. Visit gdp.walmart.com/supply-chain-ais first.' };
  }

  const session = cookie.value;
  const now     = Date.now();

  // Debounce — skip if same session pushed recently (unless forced by popup)
  if (!force && session === lastAISSess && lastAISSyncAt && (now - lastAISSyncAt) < AIS_DEBOUNCE_MS) {
    console.log('[RDC AIS Sync] Skipping push — same session, within debounce window.');
    return { ok: true, skipped: true };
  }

  lastAISSess   = session;
  lastAISSyncAt = now;

  return pushAISSession(session);
}

function pushAISSession(session) {
  const synced_at = new Date().toISOString();
  return fetch(DASHBOARD_AIS_URL, {
    method:  'POST',
    headers: { 'Content-Type': 'application/json' },
    body:    JSON.stringify({ session, synced_at }),
  })
  .then(r => {
    const ok = r.ok;
    chrome.storage.local.set({
      ais_session_preview:  session.slice(0, 20) + '\u2026',
      ais_last_synced_at:   synced_at,
      ais_dashboard_synced: ok,
    });
    if (ok) {
      console.log('[RDC AIS Sync] rack.session pushed OK.');
    } else {
      console.warn('[RDC AIS Sync] Dashboard returned', r.status);
    }
    return { ok, synced_at };
  })
  .catch(err => {
    chrome.storage.local.set({ ais_dashboard_synced: false });
    console.warn('[RDC AIS Sync] Dashboard unreachable:', err.message);
    return { ok: false, error: err.message };
  });
}

// ─────────────────────────────────────────────────────────────────────────────
// 3. SSOTOKEN push helper
// ─────────────────────────────────────────────────────────────────────────────
function pushToken(token, synced_at) {
  fetch(DASHBOARD_TOKEN_URL, {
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
    if (r.ok) console.log('[RDC Token Sync] Token pushed OK.');
    else       console.warn('[RDC Token Sync] Dashboard returned', r.status);
  })
  .catch(err => {
    chrome.storage.local.set({ dashboard_reachable: false });
    console.warn('[RDC Token Sync] Dashboard unreachable:', err.message);
  });
}
