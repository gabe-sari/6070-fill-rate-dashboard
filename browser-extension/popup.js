/**
 * popup.js — RDC Token Sync Extension popup
 *
 * Shows status for:
 *   - GDP SSOTOKEN sync (header interception from gdp.walmart.com)
 *   - AIS Looker rack.session cookie (chrome.cookies read from lookersc.walmart.com)
 *   - GLS WMT-Token (sessionStorage interception from nimservices GLS SPA)
 */

const DASHBOARD_STATUS_URL = 'http://localhost:8001/api/token-status';
const DASHBOARD_AIS_URL    = 'http://localhost:8001/api/looker-status';
const DASHBOARD_GLS_URL    = 'http://localhost:8001/api/gls-status';

const dashBadge    = document.getElementById('dash-badge');
const tokenBadge   = document.getElementById('token-badge');
const tokenPreview = document.getElementById('token-preview');
const tokenTime    = document.getElementById('token-time');
const pingBtn      = document.getElementById('ping-btn');

const aisBadge     = document.getElementById('ais-badge');
const aisPreview   = document.getElementById('ais-preview');
const aisTime      = document.getElementById('ais-time');
const aisSyncBtn   = document.getElementById('ais-sync-btn');
const aisSyncStatus= document.getElementById('ais-sync-status');

const glsBadge      = document.getElementById('gls-badge');
const glsPreview    = document.getElementById('gls-preview');
const glsTime       = document.getElementById('gls-time');
const glsSyncBtn    = document.getElementById('gls-sync-btn');
const glsSyncStatus = document.getElementById('gls-sync-status');

// ── Helpers ───────────────────────────────────────────────────────────────────
function setBadge(el, text, cls) {
  el.textContent = text;
  el.className   = `badge ${cls}`;
}

function relativeTime(isoString) {
  if (!isoString) return '';
  const diff = Math.round((Date.now() - new Date(isoString).getTime()) / 1000);
  if (diff <  60)   return `${diff}s ago`;
  if (diff < 3600)  return `${Math.round(diff / 60)}m ago`;
  return `${Math.round(diff / 3600)}h ago`;
}

// ── GDP Token status ──────────────────────────────────────────────────────────
function refreshTokenStatus() {
  fetch(DASHBOARD_STATUS_URL, { cache: 'no-store' })
    .then(r => r.json())
    .then(data => {
      setBadge(dashBadge, '\u2705 Connected', 'green');

      if (data.token_set) {
        const fresh = data.token_age_seconds != null && data.token_age_seconds < 600;
        setBadge(tokenBadge, fresh ? '\u26A1 Fresh' : '\u26A0 Aging', fresh ? 'green' : 'yellow');
        tokenPreview.textContent = data.token_preview || '(token set)';
        tokenTime.textContent    = data.last_synced_at
          ? `Last synced: ${relativeTime(data.last_synced_at)} (${new Date(data.last_synced_at).toLocaleTimeString()})`
          : '';
      } else {
        setBadge(tokenBadge, 'Not synced yet', 'gray');
        tokenPreview.textContent = '\u2014 browse gdp.walmart.com to trigger a sync \u2014';
        tokenTime.textContent    = '';
      }
    })
    .catch(() => {
      setBadge(dashBadge, '\u274C Offline', 'red');
      setBadge(tokenBadge, 'Unknown', 'gray');
    });

  // Fallback from local extension storage
  chrome.storage.local.get(
    ['last_token_preview', 'last_synced_at', 'dashboard_reachable'],
    (items) => {
      if (items.last_token_preview && !items.dashboard_reachable) {
        tokenPreview.textContent = items.last_token_preview;
        tokenTime.textContent    = items.last_synced_at
          ? `Last synced: ${relativeTime(items.last_synced_at)}`
          : '';
      }
    }
  );
}

// ── AIS Looker Cookie status ──────────────────────────────────────────────────
function refreshAISStatus() {
  fetch(DASHBOARD_AIS_URL, { cache: 'no-store' })
    .then(r => r.json())
    .then(data => {
      if (data.session_set) {
        const savedAt = data.saved_at ? new Date(data.saved_at) : null;
        const ageS    = savedAt ? (Date.now() - savedAt.getTime()) / 1000 : null;
        const fresh   = ageS != null && ageS < 3600; // <1 hr = fresh
        setBadge(aisBadge, fresh ? '\u2705 Synced' : '\u26A0 Aging', fresh ? 'green' : 'yellow');
        aisPreview.textContent = '\u2714 rack.session saved to dashboard';
        aisTime.textContent    = savedAt
          ? `Last synced: ${relativeTime(savedAt.toISOString())} (${savedAt.toLocaleTimeString()})`
          : '';
      } else {
        setBadge(aisBadge, 'Not synced', 'gray');
        aisPreview.textContent = '\u2014 visit supply-chain-ais to auto-sync \u2014';
        aisTime.textContent    = '';
      }
    })
    .catch(() => {
      setBadge(aisBadge, 'Unknown', 'gray');
    });

  // Also pull from local extension storage as fallback
  chrome.storage.local.get(
    ['ais_session_preview', 'ais_xsrf_found', 'ais_last_synced_at', 'ais_dashboard_synced'],
    (items) => {
      if (items.ais_session_preview && items.ais_dashboard_synced) {
        const xsrfNote = items.ais_xsrf_found === false ? ' ⚠️ no XSRF' : '';
        aisPreview.textContent = '✔ ' + items.ais_session_preview + xsrfNote;
        if (items.ais_last_synced_at) {
          aisTime.textContent = `Last synced: ${relativeTime(items.ais_last_synced_at)}`;
        }
      }
    }
  );
}

function refreshStatus() {
  refreshTokenStatus();
  refreshAISStatus();
  refreshGLSStatus();
}

// ── GLS WMT-Token status ───────────────────────────────────────────────
function refreshGLSStatus() {
  // Try the dashboard API first
  fetch(DASHBOARD_GLS_URL, { cache: 'no-store' })
    .then(r => r.json())
    .then(data => {
      if (data.token_set) {
        const savedAt = data.saved_at ? new Date(data.saved_at) : null;
        const ageS    = savedAt ? (Date.now() - savedAt.getTime()) / 1000 : null;
        const fresh   = ageS != null && ageS < 3600;
        setBadge(glsBadge, fresh ? '\u2705 Synced' : '\u26A0 Aging', fresh ? 'green' : 'yellow');
        const jNote = data.session_set ? '' : ' \u26a0\ufe0f no JSESSIONID';
        glsPreview.textContent = data.user_id ? `\u2714 WMT-Token \u2014 ${data.user_id}${jNote}` : `\u2714 WMT-Token saved${jNote}`;
        glsTime.textContent    = savedAt
          ? `Last synced: ${relativeTime(savedAt.toISOString())} (${savedAt.toLocaleTimeString()})`
          : '';
      } else {
        setBadge(glsBadge, 'Not synced', 'gray');
        glsPreview.textContent = '\u2014 visit GLS Move Management first \u2014';
        glsTime.textContent    = '';
      }
    })
    .catch(() => { setBadge(glsBadge, 'Unknown', 'gray'); });

  // Fallback from local storage
  chrome.storage.local.get(
    ['gls_token_preview', 'gls_user_id', 'gls_last_synced_at', 'gls_dashboard_synced'],
    (items) => {
      if (items.gls_token_preview && items.gls_dashboard_synced) {
        const who = items.gls_user_id ? ` — ${items.gls_user_id}` : '';
        glsPreview.textContent = '\u2714 WMT-Token' + who;
        if (items.gls_last_synced_at) {
          glsTime.textContent = `Last synced: ${relativeTime(items.gls_last_synced_at)}`;
        }
      }
    }
  );
}

// ── Ping button ───────────────────────────────────────────────────────────────
pingBtn.addEventListener('click', () => {
  pingBtn.textContent = 'Pinging\u2026';
  pingBtn.disabled    = true;
  refreshStatus();
  setTimeout(() => {
    pingBtn.textContent = '\uD83D\uDCE1 Ping Dashboard';
    pingBtn.disabled    = false;
  }, 1500);
});

// ── AIS "Sync Now" button ─────────────────────────────────────────────────────
aisSyncBtn.addEventListener('click', () => {
  aisSyncBtn.disabled    = true;
  aisSyncBtn.textContent = 'Syncing\u2026';
  aisSyncStatus.textContent = '';
  aisSyncStatus.style.color = '#888';

  chrome.runtime.sendMessage({ type: 'SYNC_AIS_COOKIE_NOW' }, (result) => {
    aisSyncBtn.disabled    = false;
    aisSyncBtn.textContent = '\uD83D\uDD04 Sync Trailer Cookie Now';

    if (chrome.runtime.lastError) {
      aisSyncStatus.textContent = '\u274C Extension error: ' + chrome.runtime.lastError.message;
      aisSyncStatus.style.color = '#ea1100';
      return;
    }

    if (result && result.ok) {
      const xsrfNote = result.xsrf_found ? '' : ' ⚠️ XSRF-TOKEN missing — lookup may fail';
      aisSyncStatus.textContent = '✅ Synced!' + xsrfNote;
      aisSyncStatus.style.color = result.xsrf_found ? '#2a8703' : '#995213';
      refreshAISStatus();
    } else if (result && result.skipped) {
      aisSyncStatus.textContent = '✔ Already synced (no change).';
      aisSyncStatus.style.color = '#888';
    } else {
      const msg = (result && result.error) || 'Cookie not found.';
      aisSyncStatus.textContent = '⚠ ' + msg;
      aisSyncStatus.style.color = '#995213';
    }
  });
});

// ── GLS "Sync GLS Token" button ───────────────────────────────────────────
glsSyncBtn.addEventListener('click', () => {
  glsSyncBtn.disabled    = true;
  glsSyncBtn.textContent = 'Syncing\u2026';
  glsSyncStatus.textContent = '';
  glsSyncStatus.style.color = '#888';

  chrome.runtime.sendMessage({ type: 'SYNC_GLS_TOKEN_NOW' }, (result) => {
    glsSyncBtn.disabled    = false;
    glsSyncBtn.textContent = '\uD83D\uDD04 Sync GLS Token Now';

    if (chrome.runtime.lastError) {
      glsSyncStatus.textContent = '\u274C ' + chrome.runtime.lastError.message;
      glsSyncStatus.style.color = '#ea1100';
      return;
    }
    if (result && result.ok) {
      glsSyncStatus.textContent = '\u2705 GLS token synced!';
      glsSyncStatus.style.color = '#2a8703';
      refreshGLSStatus();
    } else {
      const msg = (result && result.error) || 'Token not captured yet. Open GLS in your browser first.';
      glsSyncStatus.textContent = '\u26A0 ' + msg;
      glsSyncStatus.style.color = '#995213';
    }
  });
});

// ── Manual GDP token paste ────────────────────────────────────────────────────
const manualInput  = document.getElementById('manual-token');
const manualBtn    = document.getElementById('manual-send-btn');
const manualStatus = document.getElementById('manual-status');

manualBtn.addEventListener('click', () => {
  const token = (manualInput.value || '').trim();
  if (!token) {
    manualStatus.textContent = '⚠️ Paste a token first.';
    manualStatus.style.color = '#995213';
    return;
  }

  manualBtn.disabled    = true;
  manualBtn.textContent = 'Sending…';
  manualStatus.textContent = '';

  fetch('http://localhost:8001/api/update-token', {
    method:  'POST',
    headers: { 'Content-Type': 'application/json' },
    body:    JSON.stringify({ token, synced_at: new Date().toISOString() }),
  })
  .then(r => r.json())
  .then(data => {
    manualStatus.textContent = `✅ Sent! Preview: ${data.preview}`;
    manualStatus.style.color = '#2a8703';
    manualInput.value = '';
    refreshTokenStatus();
  })
  .catch(() => {
    manualStatus.textContent = '❌ Dashboard unreachable — is the server running?';
    manualStatus.style.color = '#ea1100';
  })
  .finally(() => {
    manualBtn.disabled    = false;
    manualBtn.textContent = '📤 Send Token to Dashboard';
  });
});

// ── Manual GLS token paste ───────────────────────────────────────────────────
const manualGLSInput  = document.getElementById('manual-gls-token');
const manualGLSBtn    = document.getElementById('manual-gls-send-btn');
const manualGLSStatus = document.getElementById('manual-gls-status');

manualGLSBtn.addEventListener('click', () => {
  const token = (manualGLSInput.value || '').trim();
  if (!token) {
    manualGLSStatus.textContent = '\u26a0\ufe0f Paste a WMT-Token first.';
    manualGLSStatus.style.color = '#995213';
    return;
  }

  manualGLSBtn.disabled    = true;
  manualGLSBtn.textContent = 'Sending\u2026';
  manualGLSStatus.textContent = '';

  // The extension endpoint accepts the same fields as the auto-capture path.
  // user_id / bu_id / security_id will be blank from a manual paste — that's fine.
  fetch('http://localhost:8001/api/update-gls-token', {
    method:  'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({
      token,
      user_id:     '',
      bu_id:       '',
      security_id: '',
      jsessionid:  '',
      synced_at:   new Date().toISOString(),
    }),
  })
  .then(r => r.json())
  .then(() => {
    // Also persist to extension storage so SW re-syncs survive restarts
    chrome.storage.local.set({ _gls_token_raw: token });
    manualGLSStatus.textContent = '\u2705 GLS Token sent!';
    manualGLSStatus.style.color = '#2a8703';
    manualGLSInput.value = '';
    refreshGLSStatus();
  })
  .catch(() => {
    manualGLSStatus.textContent = '\u274c Dashboard unreachable \u2014 is the server running?';
    manualGLSStatus.style.color = '#ea1100';
  })
  .finally(() => {
    manualGLSBtn.disabled    = false;
    manualGLSBtn.textContent = '\uD83D\uDCE4 Send GLS Token to Dashboard';
  });
});

// ── Boot: refresh on open, then every 5 s while popup is open ────────────────
refreshStatus();
setInterval(refreshStatus, 5_000);
