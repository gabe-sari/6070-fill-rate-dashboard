# 03 — Security Review

## Authentication & Authorization

| Question | Answer |
|---|---|
| Does the app create its own user accounts? | **No** |
| Does the app store passwords? | **No** |
| How does a user authenticate? | Via their existing Walmart SSO session on gdp.walmart.com |
| Who can access the dashboard? | Anyone on the Walmart internal network (Eagle WiFi / VPN) who has GDP access |
| Is there role-based access control? | Not currently — same scope as GDP portal access |

## SSOTOKEN Handling

The SSOTOKEN is the standard Walmart PingFed session token that the user's
browser already sends to GDP on every page load. The extension intercepts it
from outbound requests and forwards it to the dashboard server.

| Concern | Detail |
|---|---|
| Is the token stored on disk? | **No** — held in server process memory only |
| Is the token logged? | **No** — only a 20-character preview is logged for debugging |
| Is the token transmitted outside Walmart's network? | **No** — server only calls `api.obsl.walmart.com` which is internal |
| What happens when the token expires? | The next GDP page load triggers a fresh sync via the extension |
| Can another user's token be used? | Only if they share a browser session — standard SSO risk, not introduced by this app |

## Data Classification

| Data Type | Classification | Stored? |
|---|---|---|
| Fill rate exception records | Internal — General Business | No (in-memory only) |
| Item numbers & descriptions | Internal — General Business | No |
| DC timestamps | Internal — General Business | No |
| SSOTOKEN | Internal — Credential | No (memory only) |
| Customer data | N/A — none accessed | N/A |
| Associate PII | N/A — none accessed | N/A |
| HIPAA / patient data | N/A — none accessed | N/A |

## Network Security

- App runs **inside** the Walmart internal network only
- All outbound API calls go to `api.obsl.walmart.com` — an existing,
  approved Walmart internal endpoint
- No data leaves the corporate network
- No public internet exposure required
- HTTPS used for all external API calls

## Browser Extension Security

- Extension operates only on `gdp.walmart.com` and `api.obsl.walmart.com`
- It does **not** read page content, DOM, or any user input outside of
  the specific `ssotoken` request header
- No data is sent to any third-party service
- Extension source code is fully available for review at:
  `browser-extension/` in the project repository
- Extension is loaded as an **unpacked extension** (developer mode) or
  can be distributed via Group Policy as a force-installed extension
  using the local path — no Chrome Web Store submission required

## InfoSec Alignment

This application follows the same data access pattern as a user manually
browsing `gdp.walmart.com`. It does not:
- Expand the data a user can access beyond their existing GDP permissions
- Store, export, or transmit data outside Walmart's network
- Introduce new credentials or authentication mechanisms
- Access any system beyond what GDP already exposes to authorized users

**Recommendation:** This app qualifies as an internal tooling application
and should be treated similarly to other internal operational dashboards
running on Walmart's corporate network.