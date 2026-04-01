# 05 — Network Requirements

## Summary

This app requires **no new external network access**. Every URL it communicates
with is already accessed by users through the GDP portal today.

## Outbound Connections FROM the Server

| Destination | Protocol | Port | Purpose | Existing? |
|---|---|---|---|---|
| `api.obsl.walmart.com` | HTTPS | 443 | GDP GraphQL API (fill rate data) | ✅ Yes — GDP portal uses this today |
| `pypi.ci.artifacts.walmart.com` | HTTPS | 443 | Python package install (setup only, not runtime) | ✅ Yes — internal Artifactory |

## Inbound Connections TO the Server

| Source | Protocol | Port | Purpose |
|---|---|---|---|
| Internal Walmart network users | HTTP | 8001 | Dashboard web UI access |
| User browsers (Edge extension) | HTTP | 8001 | Token sync from browser extension |

> Port 8001 can be changed to any available port. If placed behind a
> reverse proxy (nginx, IIS), standard port 80/443 can be used instead.

## Browser-Side Connections (from user's browser, not the server)

| Destination | Purpose | Existing? |
|---|---|---|
| `gdp.walmart.com` | User browses GDP normally | ✅ Already allowed |
| `api.obsl.walmart.com` | GDP makes API calls (extension reads these) | ✅ Already allowed |
| `[server-hostname]:8001` | Browser loads the dashboard | 🆕 New — internal only |
| `cdn.tailwindcss.com` | CSS framework (optional — can be bundled) | ✅ Standard CDN |
| `cdn.jsdelivr.net` | Chart.js (optional — can be bundled) | ✅ Standard CDN |

## Firewall Rule Summary

### Rules Required (New)

| Rule | From | To | Port | Protocol |
|---|---|---|---|---|
| Allow dashboard access | Internal users (10.x.x.x / Eagle) | Server IP | 8001 | TCP |

### Rules Already in Place (No Change Needed)

| Rule | Notes |
|---|---|
| Outbound HTTPS to `api.obsl.walmart.com` | GDP users already have this |
| Outbound HTTPS to Artifactory | Standard Walmart dev tooling |

## Proxy Configuration

If the server sits behind Walmart's corporate proxy (`sysproxy.wal-mart.com:8080`),
the following environment variables should be set before running the app:

```bash
HTTP_PROXY=http://sysproxy.wal-mart.com:8080
HTTPS_PROXY=http://sysproxy.wal-mart.com:8080
```