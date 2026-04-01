/**
 * content.js — Injected into gdp.walmart.com
 *
 * Wraps window.fetch and XMLHttpRequest.setRequestHeader to intercept
 * the ssotoken header before it leaves the page. Sends it to the
 * background service worker via chrome.runtime.sendMessage.
 *
 * This approach is more reliable than webRequest in MV3 because:
 *  - Runs in the page context (no service-worker lifecycle issues)
 *  - Works in both Chrome and Edge
 *  - Captures the token at the exact moment the page sends it
 */
(function () {
  'use strict';

  let lastToken = null;

  function sendToken(token) {
    if (!token || token === lastToken) return;
    lastToken = token;
    try {
      chrome.runtime.sendMessage({
        type:      'SSOTOKEN_FOUND',
        token:     token,
        synced_at: new Date().toISOString(),
      });
    } catch (e) {
      // extension context invalidated — ignore
    }
  }

  // ── Intercept fetch ───────────────────────────────────────────────────────
  const _fetch = window.fetch.bind(window);
  window.fetch = function (input, init) {
    try {
      const headers = init && init.headers;
      if (headers) {
        if (typeof headers.get === 'function') {
          // Headers object
          const t = headers.get('ssotoken');
          if (t) sendToken(t);
        } else if (typeof headers === 'object') {
          // Plain object
          const t = headers['ssotoken'] || headers['ssoToken'];
          if (t) sendToken(t);
        }
      }
    } catch (e) { /* ignore */ }
    return _fetch(input, init);
  };

  // ── Intercept XMLHttpRequest ──────────────────────────────────────────────
  const _setHeader = XMLHttpRequest.prototype.setRequestHeader;
  XMLHttpRequest.prototype.setRequestHeader = function (name, value) {
    if (typeof name === 'string' && name.toLowerCase() === 'ssotoken') {
      sendToken(value);
    }
    return _setHeader.apply(this, arguments);
  };

})();