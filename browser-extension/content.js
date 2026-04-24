/**
 * content.js  (runs in ISOLATED extension world on gdp.walmart.com)
 *
 * content_main.js (MAIN world, same manifest entry) handles fetch/XHR wrapping.
 * This file handles:
 *   1. Relaying window.postMessage from content_main.js → background SW
 *   2. Polling localStorage / sessionStorage / cookies as a fallback
 *   3. Asking background to grab the AIS rack.session cookie on page load
 *   4. Keeping the background service worker alive with 20-second pings
 */

// ── 1. Relay postMessages from MAIN-world script → background ─────────────────
window.addEventListener('message', (event) => {
  if (event.source !== window) return;
  if (!event.data || event.data.__rdcType !== 'SSOTOKEN') return;
  try {
    chrome.runtime.sendMessage({
      type:      'SSOTOKEN_FOUND',
      token:     event.data.token,
      synced_at: new Date().toISOString(),
    });
  } catch (_) {}
});

// ── 2. Poll localStorage / sessionStorage / cookies (fallback) ────────────────
const TOKEN_KEYS = ['ssotoken', 'ssoToken', 'SSOTOKEN', 'authToken'];
let lastPolled = null;

function pollStorage() {
  try {
    for (const k of TOKEN_KEYS) {
      const v = localStorage.getItem(k) || sessionStorage.getItem(k);
      if (v && v.length > 20 && v !== lastPolled) {
        lastPolled = v;
        chrome.runtime.sendMessage({ type: 'SSOTOKEN_FOUND', token: v, synced_at: new Date().toISOString() });
        return;
      }
    }
    for (const part of document.cookie.split(';')) {
      const [name, val] = part.trim().split('=');
      if (name && TOKEN_KEYS.some(k => k.toLowerCase() === name.toLowerCase()) && val && val.length > 20) {
        const decoded = decodeURIComponent(val);
        if (decoded !== lastPolled) {
          lastPolled = decoded;
          chrome.runtime.sendMessage({ type: 'SSOTOKEN_FOUND', token: decoded, synced_at: new Date().toISOString() });
        }
        return;
      }
    }
  } catch (_) {}
}

pollStorage();
setInterval(pollStorage, 4000);

// ── 3. Ask background to grab AIS rack.session cookie ─────────────────────────
function requestAISCookieSync() {
  try { chrome.runtime.sendMessage({ type: 'CHECK_AIS_COOKIE' }); } catch (_) {}
}
requestAISCookieSync();
setTimeout(requestAISCookieSync, 5_000);

// ── 4. Keepalive — prevent the MV3 service worker from going idle ─────────────
// The SW dies after ~30 s of inactivity. Content scripts live as long as the
// tab is open, so we ping every 20 s to keep the SW (and its webRequest
// listeners) alive.
function keepSWAlive() {
  try { chrome.runtime.sendMessage({ type: 'KEEPALIVE' }); } catch (_) {}
}
keepSWAlive();
setInterval(keepSWAlive, 20_000);
