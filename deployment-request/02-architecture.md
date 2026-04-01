# 02 — Technical Architecture

## Overview

```
┌─────────────────────────────────────────────────────────┐
│                  Walmart Internal Network                │
│                                                         │
│  ┌──────────────┐     ┌─────────────────────────────┐  │
│  │  User Browser│     │     RDC Fill Rate Server    │  │
│  │  (Edge)      │     │   (Internal Host / GCP)     │  │
│  │              │     │                             │  │
│  │  Extension   │────▶│  FastAPI (Python)           │  │
│  │  (auto-sync  │     │  ├── /api/fetch-gdp         │  │
│  │   SSOTOKEN)  │     │  ├── /api/upload-csv        │  │
│  │              │     │  ├── /api/update-token      │  │
│  │  Dashboard   │────▶│  └── /api/token-status      │  │
│  │  (browser UI)│◀────│                             │  │
│  └──────────────┘     │  DataProcessor (pandas)     │  │
│         │             │  Jinja2 Templates + HTMX    │  │
│         │             └─────────────────────────────┘  │
│         │                          │                   │
│         ▼                          ▼                   │
│  gdp.walmart.com        api.obsl.walmart.com           │
│  (user browses GDP)     (GDP GraphQL API)              │
└─────────────────────────────────────────────────────────┘
```

## Tech Stack

| Layer | Technology | Notes |
|---|---|---|
| Backend | Python 3.13 + FastAPI | REST API + HTML rendering |
| Data Processing | pandas | In-memory, no database |
| Templating | Jinja2 + HTMX | Server-side rendered HTML |
| Styling | Tailwind CSS | CDN, no build step |
| Charts | Chart.js | CDN, browser-side only |
| ASGI Server | Uvicorn | Serves the FastAPI app |
| Browser Extension | Manifest V3 (Edge/Chrome) | Auto-syncs SSOTOKEN |
| Data Source | GDP GraphQL API | `api.obsl.walmart.com` |
| Storage | None — stateless | No database, no file writes |

## Key Design Decisions

### Stateless / No Database
The app holds no persistent state. Every request fetches fresh data from GDP
or processes an uploaded CSV. There is nothing to back up, migrate, or secure
beyond the server process itself.

### No Stored Credentials
The SSOTOKEN is held **in memory only** for the duration of the server
process. It is never written to disk, logged, or transmitted outside of
Walmart's internal network. The token is the same credential the user's
browser already sends to GDP on every page load.

### No External Dependencies at Runtime
All CDN resources (Tailwind, Chart.js) are loaded from standard CDNs.
For a fully air-gapped deployment these can be bundled locally — flagged
as an optional hardening step in the deployment guide.

## Data Flow — GDP Fetch Path

```
1. User opens gdp.walmart.com in Edge
2. Browser extension intercepts outbound fetch() calls, extracts ssotoken
3. Extension POSTs { token } to /api/update-token on the dashboard server
4. Token stored in server memory (per-process, not persisted)
5. User opens dashboard, selects date range, clicks "Fetch"
6. Server POSTs GraphQL query to api.obsl.walmart.com with the token
7. GDP returns JSON rows
8. pandas processes rows → SLA calculations, gap analysis
9. Server renders HTML response → browser displays dashboard
```

## Data Flow — CSV Upload Path

```
1. User downloads CSV from GDP manually
2. User uploads CSV via dashboard UI
3. Server reads CSV into pandas DataFrame (in memory)
4. Same analysis pipeline as GDP fetch path
5. CSV is not written to disk — processed in memory only
```

## Browser Extension Architecture

```
content.js (injected into gdp.walmart.com)
  └── Wraps window.fetch + XMLHttpRequest
  └── On ssotoken header detected → postMessage
        ↓
background.js (service worker)
  └── Receives postMessage via chrome.runtime.onMessage
  └── POSTs token to /api/update-token
```