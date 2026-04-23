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
const DASHBOARD_GLS_URL    = 'http://localhost:8001/api/update-gls-token';  // extension-format endpoint
const LOOKER_ORIGIN        = 'https://lookersc.walmart.com';
const GLS_ORIGIN           = 'http://nimservices.s06070.us.wal-mart.com:7099';
const LOOKER_COOKIE_NAME   = 'rack.session';
const DEBOUNCE_MS          = 5_000;
const AIS_DEBOUNCE_MS      = 30_000;  // cookie changes less often than the token
const GLS_DEBOUNCE_MS      = 30_000;  // WMT-Token changes only on new GLS session

let lastToken     = null;
let lastSyncedAt  = null;
let lastAISSess   = null;
let lastAISSyncAt = null;
let lastGLSToken      = null;
let lastGLSSyncAt     = null;
let lastGLSUserId     = null;
let lastGLSBuId       = null;
let lastGLSSecId      = null;
let lastGLSJsessionId = null;  // captured from Set-Cookie via webRequest

// ── Restore GLS state from storage on service-worker startup ─────────────────
// MV3 service workers are killed and restarted regularly. Without this,
// lastGLSToken is always null after a restart, so the popup "Sync Now" button
// silently fails even though we captured a valid token earlier.
chrome.storage.local.get(
  ['_gls_token_raw', '_gls_user_id_raw', '_gls_bu_id_raw', '_gls_sec_id_raw', '_gls_jsessionid_raw'],
  (items) => {
    if (items._gls_token_raw) {
      lastGLSToken      = items._gls_token_raw;
      lastGLSUserId     = items._gls_user_id_raw    || '';
      lastGLSBuId       = items._gls_bu_id_raw      || '';
      lastGLSSecId      = items._gls_sec_id_raw     || '';
      lastGLSJsessionId = items._gls_jsessionid_raw || '';
      console.log('[RDC GLS Sync] Restored token from storage on SW startup. User:', lastGLSUserId);
      // Auto-push to dashboard so a server restart self-heals without user action.
      pushGLSToken(lastGLSToken, lastGLSUserId, lastGLSBuId, lastGLSSecId, new Date().toISOString());
    }
  }
);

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

  // GLS page just loaded — grab JSESSIONID early (WMT-Token may not be
  // in sessionStorage yet; it'll include it when it fires via GLS_TOKEN_FOUND)
  if (msg.type === 'CHECK_GLS_COOKIE') {
    readGLSJsessionId().then(jsid => {
      if (jsid) {
        chrome.storage.local.set({ gls_jsessionid_set: true });
        console.log('[RDC GLS Sync] JSESSIONID pre-captured on page load.');
      }
    });
  }

  // GLS token from content_gls.js
  if (msg.type === 'GLS_TOKEN_FOUND' && msg.token) {
    const now = Date.now();
    if (msg.token === lastGLSToken && lastGLSSyncAt && (now - lastGLSSyncAt) < GLS_DEBOUNCE_MS) return;
    lastGLSToken  = msg.token;
    lastGLSUserId = msg.user_id     || '';
    lastGLSBuId   = msg.bu_id       || '';
    lastGLSSecId  = msg.security_id || '';
    lastGLSSyncAt = now;
    // Persist raw creds so they survive service-worker restarts
    chrome.storage.local.set({
      _gls_token_raw:   lastGLSToken,
      _gls_user_id_raw: lastGLSUserId,
      _gls_bu_id_raw:   lastGLSBuId,
      _gls_sec_id_raw:  lastGLSSecId,
    });
    pushGLSToken(lastGLSToken, lastGLSUserId, lastGLSBuId, lastGLSSecId, msg.synced_at);
  }

  // Popup "Sync GLS Token" button — force immediate push using stored creds
  if (msg.type === 'SYNC_GLS_TOKEN_NOW') {
    if (lastGLSToken) {
      pushGLSToken(lastGLSToken, lastGLSUserId, lastGLSBuId, lastGLSSecId, new Date().toISOString())
        .then(r => { try { sendResponse(r); } catch(_) {} });
    } else {
      // No WMT-Token captured yet, but try pushing JSESSIONID alone so it
      // at least gets stored for when the token arrives.
      readGLSJsessionId().then(jsid => {
        const msg = jsid
          ? 'JSESSIONID captured but WMT-Token missing \u2014 open GLS Move Management.'
          : 'No GLS credentials captured yet. Open GLS Move Management in your browser first.';
        sendResponse({ ok: false, jsessionid_set: !!jsid, error: msg });
      });
    }
    return true;
  }
});

// ─────────────────────────────────────────────────────────────────────────────
// 2. AIS rack.session — read with chrome.cookies API, push to dashboard
// ─────────────────────────────────────────────────────────────────────────────
async function readAndPushAISCookie(force = false) {
  let sessionCookie, xsrfCookie;
  try {
    [sessionCookie, xsrfCookie] = await Promise.all([
      chrome.cookies.get({ url: LOOKER_ORIGIN, name: 'rack.session' }),
      chrome.cookies.get({ url: LOOKER_ORIGIN, name: 'XSRF-TOKEN'   }),
    ]);
  } catch (err) {
    console.warn('[RDC AIS Sync] cookies.get failed:', err.message);
    return { ok: false, error: err.message };
  }

  if (!sessionCookie || !sessionCookie.value) {
    console.log('[RDC AIS Sync] rack.session not found — visit supply-chain-ais first.');
    return { ok: false, error: 'Cookie not found. Visit gdp.walmart.com/supply-chain-ais first.' };
  }

  const session = sessionCookie.value;
  const xsrf    = xsrfCookie?.value || '';
  const now     = Date.now();

  if (!xsrf) {
    console.warn('[RDC AIS Sync] XSRF-TOKEN not found — Looker may reject with 403. Try refreshing supply-chain-ais.');
  }

  // Debounce on session+xsrf combo (unless forced)
  const combo = session + '|' + xsrf;
  if (!force && combo === lastAISSess && lastAISSyncAt && (now - lastAISSyncAt) < AIS_DEBOUNCE_MS) {
    console.log('[RDC AIS Sync] Skipping — same cookies, within debounce window.');
    return { ok: true, skipped: true };
  }

  lastAISSess   = combo;
  lastAISSyncAt = now;

  return pushAISSession(session, xsrf);
}

function pushAISSession(session, xsrf) {
  const synced_at = new Date().toISOString();
  return fetch(DASHBOARD_AIS_URL, {
    method:  'POST',
    headers: { 'Content-Type': 'application/json' },
    body:    JSON.stringify({ session, xsrf_token: xsrf, synced_at }),
  })
  .then(r => {
    const ok = r.ok;
    chrome.storage.local.set({
      ais_session_preview:  session.slice(0, 20) + '\u2026',
      ais_xsrf_found:       !!xsrf,
      ais_last_synced_at:   synced_at,
      ais_dashboard_synced: ok,
    });
    if (ok) console.log('[RDC AIS Sync] Both cookies pushed OK. XSRF:', xsrf ? 'yes' : 'MISSING');
    else     console.warn('[RDC AIS Sync] Dashboard returned', r.status);
    return { ok, synced_at, xsrf_found: !!xsrf };
  })
  .catch(err => {
    chrome.storage.local.set({ ais_dashboard_synced: false });
    console.warn('[RDC AIS Sync] Dashboard unreachable:', err.message);
    return { ok: false, error: err.message };
  });
}

// ───────────────────────────────────────────────────────────────
// 4. GLS: read JSESSIONID cookie then push everything together
// ───────────────────────────────────────────────────────────────

// ── Capture JSESSIONID from Set-Cookie response header (webRequest) ──────────
// The cookie API misses path-restricted cookies (Path=/app-svc/us/06070).
// webRequest.onHeadersReceived sees every raw Set-Cookie line before the
// browser stores it, so we can reliably extract the value here.
chrome.webRequest.onHeadersReceived.addListener(
  (details) => {
    for (const header of (details.responseHeaders || [])) {
      if (header.name.toLowerCase() !== 'set-cookie') continue;
      const match = header.value.match(/JSESSIONID=([^;]+)/);
      if (!match) continue;
      const jsid = match[1];
      if (jsid === lastGLSJsessionId) return;  // no change
      lastGLSJsessionId = jsid;
      chrome.storage.local.set({ _gls_jsessionid_raw: jsid });
      console.log('[RDC GLS Sync] JSESSIONID captured from Set-Cookie:', jsid.substring(0, 8) + '...');
      // If we already have a WMT-Token, push a fresh sync immediately
      if (lastGLSToken) {
        pushGLSToken(lastGLSToken, lastGLSUserId, lastGLSBuId, lastGLSSecId, new Date().toISOString());
      }
    }
  },
  {
    urls: [
      'http://nimservices.s06070.us.wal-mart.com:7099/*',
      'http://nimservices.s06040.us.wal-mart.com:7099/*',
    ],
    types: ['xmlhttprequest', 'fetch'],
  },
  ['responseHeaders', 'extraHeaders']
);

/** Read the JSESSIONID cookie from the GLS domain.
 *
 * Uses getAll({ domain }) instead of get({ url }) so we find the cookie
 * regardless of which path, port, or scheme it was set on. get() does an
 * exact URL lookup and silently returns null if the cookie was issued on a
 * different port or path — getAll() searches the whole domain cookie jar.
 */
async function readGLSJsessionId() {
  const GLS_DOMAIN = 'nimservices.s06070.us.wal-mart.com';

  // Primary: domain-wide search — catches any path/port the cookie was set on
  try {
    const cookies = await chrome.cookies.getAll({ domain: GLS_DOMAIN, name: 'JSESSIONID' });
    if (cookies && cookies.length > 0) {
      console.log('[RDC GLS Sync] JSESSIONID found via getAll() on', GLS_DOMAIN);
      return cookies[0].value;
    }
  } catch (err) {
    console.warn('[RDC GLS Sync] cookies.getAll(JSESSIONID) failed:', err.message);
  }

  // Fallback: explicit URL lookup (original approach)
  try {
    const cookie = await chrome.cookies.get({ url: GLS_ORIGIN, name: 'JSESSIONID' });
    if (cookie && cookie.value) {
      console.log('[RDC GLS Sync] JSESSIONID found via get() at', GLS_ORIGIN);
      return cookie.value;
    }
  } catch (err) {
    console.warn('[RDC GLS Sync] cookies.get(JSESSIONID) failed for', GLS_ORIGIN, ':', err.message);
  }

  // Last resort: log ALL cookies on the domain so we can see what's actually there
  try {
    const all = await chrome.cookies.getAll({ domain: GLS_DOMAIN });
    console.warn('[RDC GLS Sync] JSESSIONID not found. All GLS cookies:',
      all.map(c => c.name).join(', ') || '(none)');
  } catch (_) {}

  return '';
}

async function pushGLSToken(token, userId, buId, securityId, synced_at) {
  synced_at = synced_at || new Date().toISOString();

  // Prefer the webRequest-captured value (most reliable); fall back to cookie API.
  const jsessionid = lastGLSJsessionId || await readGLSJsessionId();

  if (!jsessionid) {
    console.warn('[RDC GLS Sync] JSESSIONID not found — user may need to open GLS first.');
  }

  return fetch(DASHBOARD_GLS_URL, {
    method:  'POST',
    headers: { 'Content-Type': 'application/json' },
    body:    JSON.stringify({
      token,
      user_id:     userId     || '',
      bu_id:       buId       || '',
      security_id: securityId || '',
      jsessionid:  jsessionid,
      synced_at,
    }),
  })
  .then(r => {
    const ok = r.ok;
    chrome.storage.local.set({
      gls_token_preview:      token.slice(0, 20) + '\u2026',
      gls_user_id:            userId || '',
      gls_jsessionid_set:     !!jsessionid,
      gls_last_synced_at:     synced_at,
      gls_dashboard_synced:   ok,
    });
    if (ok) console.log('[RDC GLS Sync] pushed OK. User:', userId, '| JSESSIONID:', jsessionid ? 'yes' : 'MISSING');
    else     console.warn('[RDC GLS Sync] Dashboard returned', r.status);
    return { ok, synced_at, user_id: userId, jsessionid_set: !!jsessionid };
  })
  .catch(err => {
    chrome.storage.local.set({ gls_dashboard_synced: false });
    console.warn('[RDC GLS Sync] Dashboard unreachable:', err.message);
    return { ok: false, error: err.message };
  });
}

// ───────────────────────────────────────────────────────────────
// 3. SSOTOKEN push helper
// ───────────────────────────────────────────────────────────────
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
