# 07 — Deployment Guide

## Prerequisites

- Python 3.11 or higher installed on the server
- `uv` package manager installed
- Git installed
- Server is on the Walmart internal network
- Outbound HTTPS to `api.obsl.walmart.com` is allowed

---

## Step 1 — Get the Code

```bash
git clone [REPO-URL] rdc-fillrate-dashboard
cd rdc-fillrate-dashboard
```

> The repository URL will be provided by the app owner (gsarina@walmart.com).

---

## Step 2 — Create Python Environment

```bash
uv venv .venv
```

**Linux / Mac:**
```bash
source .venv/bin/activate
```

**Windows:**
```bat
.venv\Scripts\activate
```

---

## Step 3 — Install Dependencies

```bash
uv pip install -r requirements.txt \n  --index-url https://pypi.ci.artifacts.walmart.com/artifactory/api/pypi/external-pypi/simple \n  --allow-insecure-host pypi.ci.artifacts.walmart.com
```

---

## Step 4 — Configure Environment

Create a `.env` file in the project root:

```env
# Optional: pre-seed an SSOTOKEN (will be overwritten by browser extension)
# SSOTOKEN=your-token-here

# Optional: set if running behind a proxy
# HTTP_PROXY=http://sysproxy.wal-mart.com:8080
# HTTPS_PROXY=http://sysproxy.wal-mart.com:8080
```

---

## Step 5 — Test Run

```bash
python -m uvicorn main:app --host 0.0.0.0 --port 8001
```

Open a browser and navigate to `http://[server-ip]:8001`  
You should see the RDC Fill Rate Dashboard home page.

---

## Step 6 — Run as a Service (Production)

### Linux — systemd

Create `/etc/systemd/system/rdc-fillrate.service`:

```ini
[Unit]
Description=RDC Fill Rate Dashboard
After=network.target

[Service]
Type=simple
User=www-data
WorkingDirectory=/opt/rdc-fillrate-dashboard
EnvironmentFile=/opt/rdc-fillrate-dashboard/.env
ExecStart=/opt/rdc-fillrate-dashboard/.venv/bin/uvicorn main:app --host 0.0.0.0 --port 8001
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable rdc-fillrate
sudo systemctl start rdc-fillrate
```

### Windows — NSSM (Non-Sucking Service Manager)

```bat
nssm install RDCFillRate "C:\rdc-fillrate-dashboard\.venv\Scripts\python.exe"
nssm set RDCFillRate AppParameters "-m uvicorn main:app --host 0.0.0.0 --port 8001"
nssm set RDCFillRate AppDirectory "C:\rdc-fillrate-dashboard"
nssm start RDCFillRate
```

---

## Step 7 — Update Browser Extension for Shared Server

Once the server URL is known, update two lines in the extension:

**`browser-extension/background.js` line 13:**
```javascript
const DASHBOARD_URL = 'http://[YOUR-SERVER-URL]/api/update-token';
```

**`browser-extension/popup.js` line 10:**
```javascript
const DASHBOARD_STATUS_URL = 'http://[YOUR-SERVER-URL]/api/token-status';
```

Distribute the updated extension folder to all users via Group Policy
or manual install (see `06-browser-extension.md`).

---

## Step 8 — Verify

1. Open `[server-url]:8001` in Edge — dashboard loads ✅
2. Open `gdp.walmart.com` — extension auto-syncs token ✅
3. Return to dashboard, select a date range, click Fetch ✅
4. Data loads and analysis displays ✅

---

## Maintenance

| Task | Frequency | How |
|---|---|---|
| Update app code | As needed | `git pull` then restart service |
| Rotate SSOTOKEN | Automatic | Extension handles this on every GDP page load |
| Check logs | As needed | `journalctl -u rdc-fillrate` (Linux) or NSSM logs (Windows) |
| Restart service | After code update | `systemctl restart rdc-fillrate` |

## Support Contact

**App Owner:** Gabriel Sarinana Jr.  
**Email:** gsarina@walmart.com  
**Teams:** [DC 6070 Operations channel]