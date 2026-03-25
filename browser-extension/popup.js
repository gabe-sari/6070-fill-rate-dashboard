/**
 * popup.js — RDC Token Sync Extension popup
 *
 * Shows:
 *   - Whether the local dashboard is reachable
 *   - When the token was last synced + a preview
 *   - A manual ping button to test connectivity
 */

const DASHBOARD_STATUS_URL = 'http://localhost:8000/api/token-status';

const dashBadge    = document.getElementById('dash-badge');
const tokenBadge   = document.getElementById('token-badge');
const tokenPreview = document.getElementById('token-preview');
const tokenTime    = document.getElementById('token-time');
const pingBtn      = document.getElementById('ping-btn');

// ── Helpers ───────────────────────────────────────────────────────────────────
function setBadge(el, text, cls) {
  el.textContent = text;
  el.className   = `badge ${cls}`;
}

function relativeTime(isoString) {
  if (!isoString) return '';
  const diff = Math.round((Date.now() - new Date(isoString).getTime()) / 1000);
  if (diff <  60) return `${diff}s ago`;
  if (diff < 3600) return `${Math.round(diff / 60)}m ago`;
  return `${Math.round(diff / 3600)}h ago`;
}

// ── Ping the dashboard for live status ───────────────────────────────────────
function refreshStatus() {
  fetch(DASHBOARD_STATUS_URL, { cache: 'no-store' })
    .then(r => r.json())
    .then(data => {
      setBadge(dashBadge, '\u2705 Connected', 'green');

      if (data.token_set) {
        const ageMin = data.token_age_seconds
          ? Math.round(data.token_age_seconds / 60)
          : null;

        const fresh = data.token_age_seconds < 600;  // <10 min = fresh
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

  // Also pull from local storage as a fallback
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

// ── Ping button ───────────────────────────────────────────────────────────────────────
pingBtn.addEventListener('click', () => {
  pingBtn.textContent = 'Pinging\u2026';
  pingBtn.disabled    = true;
  refreshStatus();
  setTimeout(() => {
    pingBtn.textContent = '\uD83D\uDCE1 Ping Dashboard';
    pingBtn.disabled    = false;
  }, 1500);
});

// Run on open + refresh every 5 s while popup is open
refreshStatus();
setInterval(refreshStatus, 5_000);
