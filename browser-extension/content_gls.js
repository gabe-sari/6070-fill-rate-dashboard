/**
 * content_gls.js — Runs on the GLS Move Management SPA
 *
 * Captures the WMT session credentials Angular stores in sessionStorage
 * and relays them to background.js → /api/update-gls-token.
 *
 * Tokens come from: amplify.store.sessionStorage("WMT-Token") etc.
 * which is just a thin wrapper over window.sessionStorage.
 *
 * Strategy 1 (fast): inject XHR interceptor into page MAIN world so we
 *   capture the token the first time Angular's $http fires.
 *
 * Strategy 2 (reliable): poll sessionStorage every 3 s from the isolated
 *   world (content scripts can access sessionStorage of the same origin).
 */

// ── Strategy 1: XHR header interceptor in MAIN world ────────────────────────
const injected = document.createElement('script');
injected.textContent = `
(function () {
  'use strict';
  var lastToken = null;

  function relay(token, userId, buId, securityId) {
    if (!token || token === lastToken) return;
    lastToken = token;
    window.postMessage({
      __rdcType:  'GLS_TOKEN',
      token:      token,
      user_id:    userId  || '',
      bu_id:      buId    || '',
      security_id: securityId || '',
    }, '*');
  }

  /* ── XHR interceptor ──────────────────────────────────────────────────── */
  var _set = XMLHttpRequest.prototype.setRequestHeader;
  var _captured = {};

  XMLHttpRequest.prototype.setRequestHeader = function (name, value) {
    var n = (typeof name === 'string') ? name.toLowerCase() : '';
    if (n === 'wmt-token')           _captured.token       = value;
    if (n === 'wmt-userid')          _captured.user_id     = value;
    if (n === 'wmt-businessunitid')  _captured.bu_id       = value;
    if (n === 'wmt-security-id')     _captured.security_id = value;
    if (_captured.token) {
      relay(_captured.token, _captured.user_id, _captured.bu_id, _captured.security_id);
    }
    return _set.apply(this, arguments);
  };

  /* ── Fetch API interceptor ──────────────────────────────────────────────── */
  /* GLS may use fetch() rather than XHR; Angular HttpClient can use either.  */
  var _origFetch = window.fetch.bind(window);
  window.fetch = function (input, init) {
    try {
      var headers = (init && init.headers) || {};
      var get = function(h) {
        if (headers instanceof Headers) return headers.get(h) || '';
        // Plain object — try both original case and lowercase
        return headers[h] || headers[h.toLowerCase()] || '';
      };
      var t  = get('WMT-Token')       || get('wmt-token');
      var u  = get('WMT-UserId')      || get('wmt-userid');
      var b  = get('WMT-BusinessUnitId') || get('wmt-businessunitid');
      var s  = get('WMT-Security-Id') || get('wmt-security-id');
      if (t) relay(t, u, b, s);
    } catch(e) {}
    return _origFetch(input, init);
  };

  /* Scan sessionStorage on load too (token may already be there). */
  function scanSession() {
    try {
      var t  = sessionStorage.getItem('WMT-Token');
      var u  = sessionStorage.getItem('WMT-UserId');
      var b  = sessionStorage.getItem('WMT-BusinessUnitId');
      var wUser = sessionStorage.getItem('WMT-User');
      var sid = '';
      if (wUser) {
        try { sid = JSON.parse(wUser).securityId || ''; } catch(_) {}
      }
      if (t) relay(t, u, b, sid);
    } catch(e) {}
  }
  scanSession();
  setTimeout(scanSession, 2000);
  setTimeout(scanSession, 6000);
})();
`;
(document.head || document.documentElement).prepend(injected);
injected.remove();

// ── Strategy 2: poll sessionStorage from isolated world ─────────────────────
let _lastGLSToken = null;

function pollGLSSession() {
  try {
    const token  = sessionStorage.getItem('WMT-Token');
    const userId = sessionStorage.getItem('WMT-UserId');
    const buId   = sessionStorage.getItem('WMT-BusinessUnitId');

    let securityId = '';
    try {
      const wmtUser = sessionStorage.getItem('WMT-User');
      if (wmtUser) securityId = JSON.parse(wmtUser).securityId || '';
    } catch (_) {}

    if (token && token !== _lastGLSToken) {
      _lastGLSToken = token;
      chrome.runtime.sendMessage({
        type:        'GLS_TOKEN_FOUND',
        token,
        user_id:     userId      || '',
        bu_id:       buId        || '',
        security_id: securityId  || '',
        synced_at:   new Date().toISOString(),
      });
    }
  } catch (e) {}
}

pollGLSSession();
setInterval(pollGLSSession, 3000);

// ── Keep the service worker alive (MV3 SW dies after ~30 s of inactivity) ────
function keepSWAlive() {
  try { chrome.runtime.sendMessage({ type: 'KEEPALIVE' }); } catch (_) {}
}
keepSWAlive();
setInterval(keepSWAlive, 20_000);

// Pre-capture the JSESSIONID cookie via background (HttpOnly — page JS can't see it).
// This fires early so the cookie is ready even if WMT-Token hasn't appeared yet.
try { chrome.runtime.sendMessage({ type: 'CHECK_GLS_COOKIE' }); } catch (_) {}
setTimeout(() => {
  try { chrome.runtime.sendMessage({ type: 'CHECK_GLS_COOKIE' }); } catch (_) {}
}, 3_000);

// ── Relay postMessages from injected script → background ─────────────────────
window.addEventListener('message', (event) => {
  if (event.source !== window) return;
  if (!event.data || event.data.__rdcType !== 'GLS_TOKEN') return;
  try {
    chrome.runtime.sendMessage({
      type:        'GLS_TOKEN_FOUND',
      token:       event.data.token,
      user_id:     event.data.user_id     || '',
      bu_id:       event.data.bu_id       || '',
      security_id: event.data.security_id || '',
      synced_at:   new Date().toISOString(),
    });
  } catch (e) {}
});
