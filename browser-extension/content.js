/**
 * content.js  (runs in the ISOLATED extension world)
 *
 * Strategy 1 – Script-tag injection:
 *   Injects a <script> into the page DOM so it runs in the MAIN world
 *   (same JS context as the page). That script wraps window.fetch and
 *   XMLHttpRequest, then relays the token back via window.postMessage.
 *   Works in ALL Chromium/Edge versions, no 'world:MAIN' manifest flag needed.
 *
 * Strategy 2 – Storage / cookie polling:
 *   Some SPAs cache the token in localStorage, sessionStorage, or cookies.
 *   We poll every 4 s as a fallback.
 *
 * Messages flow:  page-script → postMessage → content.js → sendMessage → background.js
 */

// ── Strategy 1: inject interceptor into page MAIN world ───────────────────────
const injected = document.createElement('script');
injected.textContent = `
(function () {
  'use strict';
  var lastToken = null;

  function relay(token) {
    if (!token || token === lastToken) return;
    lastToken = token;
    window.postMessage({ __rdcType: 'SSOTOKEN', token: token }, '*');
  }

  /* wrap fetch */
  var _fetch = window.fetch.bind(window);
  window.fetch = function (input, init) {
    try {
      var h = init && init.headers;
      if (h) {
        if (typeof h.get === 'function') {
          var t = h.get('ssotoken') || h.get('ssoToken');
          if (t) relay(t);
        } else {
          var t2 = h['ssotoken'] || h['ssoToken'] || h['SSOTOKEN'];
          if (t2) relay(t2);
        }
      }
    } catch (e) {}
    return _fetch(input, init);
  };

  /* wrap XHR */
  var _set = XMLHttpRequest.prototype.setRequestHeader;
  XMLHttpRequest.prototype.setRequestHeader = function (name, value) {
    if (typeof name === 'string' && name.toLowerCase() === 'ssotoken') relay(value);
    return _set.apply(this, arguments);
  };

  /* also scan window globals + localStorage on load */
  function scanGlobals() {
    try {
      ['ssotoken','ssoToken','SSOTOKEN','authToken'].forEach(function(k) {
        var v = window[k] || localStorage.getItem(k) || sessionStorage.getItem(k);
        if (v && typeof v === 'string' && v.length > 20) relay(v);
      });
    } catch(e) {}
  }
  scanGlobals();
  setTimeout(scanGlobals, 3000);
})();
`;
(document.head || document.documentElement).prepend(injected);
injected.remove();

// ── Strategy 2: poll cookies / storage from isolated world ────────────────────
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
    // cookies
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
  } catch (e) {}
}

pollStorage();
setInterval(pollStorage, 4000);

// ── Keep the service worker alive (MV3 SW dies after ~30 s of inactivity) ────
// The SW must be running for webRequest.onBeforeSendHeaders to fire reliably.
// Content scripts live as long as the tab does, so we ping every 20 s.
function keepSWAlive() {
  try { chrome.runtime.sendMessage({ type: 'KEEPALIVE' }); } catch (_) {}
}
keepSWAlive();
setInterval(keepSWAlive, 20_000);

// ── Relay postMessages from injected script → background ──────────────────────
window.addEventListener('message', (event) => {
  if (event.source !== window) return;
  if (!event.data || event.data.__rdcType !== 'SSOTOKEN') return;
  try {
    chrome.runtime.sendMessage({
      type:      'SSOTOKEN_FOUND',
      token:     event.data.token,
      synced_at: new Date().toISOString(),
    });
  } catch (e) {}
});

// ── AIS rack.session — ask background to grab it via chrome.cookies API ────────
// Fires on page load (now) + after 5 s (lets the Looker iframe finish loading).
// Background debounces so repeated page loads don't hammer the dashboard.
function requestAISCookieSync() {
  try { chrome.runtime.sendMessage({ type: 'CHECK_AIS_COOKIE' }); } catch (_) {}
}
requestAISCookieSync();
setTimeout(requestAISCookieSync, 5_000);