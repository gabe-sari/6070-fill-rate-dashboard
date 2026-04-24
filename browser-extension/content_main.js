/**
 * content_main.js  —  runs in MAIN world (same JS context as the page)
 *
 * Declared via manifest.json "world": "MAIN" so gdp.walmart.com's CSP
 * cannot block it (browser extensions are exempt from page CSP when
 * injected via manifest, unlike <script> tag injection from isolated world).
 *
 * Wraps window.fetch and XMLHttpRequest to intercept the 'ssotoken' header,
 * then relays it via window.postMessage to the isolated-world content.js.
 *
 * NOTE: MAIN world scripts cannot use chrome.* APIs directly.
 */
(function () {
  'use strict';
  let _lastToken = null;

  function relay(token) {
    if (!token || token === _lastToken) return;
    _lastToken = token;
    window.postMessage({ __rdcType: 'SSOTOKEN', token }, '*');
  }

  // ── Wrap window.fetch ───────────────────────────────────────────────────────
  const _origFetch = window.fetch.bind(window);
  window.fetch = function (input, init) {
    try {
      const h = init && init.headers;
      if (h) {
        const t = (typeof h.get === 'function')
          ? (h.get('ssotoken') || h.get('ssoToken'))
          : (h['ssotoken'] || h['ssoToken'] || h['SSOTOKEN']);
        if (t) relay(t);
      }
    } catch (_) {}
    return _origFetch(input, init);
  };

  // ── Wrap XMLHttpRequest.setRequestHeader ───────────────────────────────────
  const _origSetHeader = XMLHttpRequest.prototype.setRequestHeader;
  XMLHttpRequest.prototype.setRequestHeader = function (name, value) {
    if (typeof name === 'string' && name.toLowerCase() === 'ssotoken') relay(value);
    return _origSetHeader.apply(this, arguments);
  };

  // ── Scan globals / storage (SPA may cache the token) ───────────────────────
  function scanGlobals() {
    try {
      ['ssotoken', 'ssoToken', 'SSOTOKEN', 'authToken'].forEach((k) => {
        const v = window[k] || localStorage.getItem(k) || sessionStorage.getItem(k);
        if (v && typeof v === 'string' && v.length > 20) relay(v);
      });
    } catch (_) {}
  }
  scanGlobals();
  setTimeout(scanGlobals, 3000);
})();
