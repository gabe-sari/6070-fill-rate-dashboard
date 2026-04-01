# 04 — Infrastructure Requirements

## Minimum Server Specifications

| Resource | Minimum | Recommended |
|---|---|---|
| CPU | 1 vCPU | 2 vCPU |
| RAM | 1 GB | 2 GB |
| Disk | 2 GB | 5 GB |
| OS | Windows Server 2019+ or Linux (Ubuntu 22.04+) | Linux preferred |
| Network | Internal Walmart network (Eagle / VPN) | — |

> **Note:** The app is stateless and holds all data in memory during a
> request. A single fetch of 4–6 weeks of fill rate data typically uses
> under 200 MB of RAM. Disk is only needed for the application files.

## Software Dependencies

| Dependency | Version | Notes |
|---|---|---|
| Python | 3.11+ | 3.13 used in development |
| uv (package manager) | Latest | Used to create venv and install deps |
| Git | Any | For deployment from repo |

### Python Packages (auto-installed via requirements)

| Package | Purpose |
|---|---|
| fastapi | Web framework |
| uvicorn | ASGI server |
| pandas | Data processing |
| httpx | Async HTTP client for GDP API calls |
| jinja2 | HTML templating |
| python-multipart | CSV file upload handling |
| python-dotenv | Environment variable loading |

All packages are available on Walmart's internal PyPI mirror:
`https://pypi.ci.artifacts.walmart.com/artifactory/api/pypi/external-pypi/simple`

## Port Requirements

| Port | Direction | Purpose |
|---|---|---|
| 8001 (or configurable) | Inbound from internal network | Dashboard web UI & API |
| 443 | Outbound to `api.obsl.walmart.com` | GDP GraphQL API calls |

## Deployment Options (in order of preference)

### Option A — GCP Cloud Run (Recommended)
- Containerized deployment, no VM management
- Auto-scales to zero when not in use (cost-efficient)
- Persistent URL assigned automatically
- Requires: GCP project with Cloud Run enabled

### Option B — Internal Windows/Linux Server
- Run as a Windows Service or systemd service
- Static IP or internal DNS hostname assigned
- Requires: A server on the Walmart internal network

### Option C — Developer Laptop (Current / Temporary)
- Each user runs the app locally on port 8001
- No shared URL — not suitable for team use
- Only recommended for individual use or demos

## URL / DNS

Requested internal hostname (if applicable):
```
rdc-fillrate.internal.walmart.com
```
or any internal hostname/IP assigned by the infrastructure team.

## Process Management

The app runs as a single `uvicorn` process:
```bash
uvicorn main:app --host 0.0.0.0 --port 8001
```

For production, it should be managed by:
- **Linux:** `systemd` service unit (provided in deployment guide)
- **Windows:** Windows Service wrapper (NSSM recommended)
- **GCP Cloud Run:** Managed automatically by the platform