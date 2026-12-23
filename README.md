# RDC Fill Rate Dashboard - DC 6070

**Real-time OBSL Exception Analysis & Root Cause Tracking**

🐺 A FastAPI + BigQuery dashboard for analyzing RDC fill rate exceptions with detailed GLS pallet tracking, TUP analysis, and SLA violation breakdowns.

---

## 🎯 Purpose

Track and analyze OBSL miss exceptions from BigQuery to identify:
- **Receipt Timing Issues** (Unload SLA, Putaway SLA violations)
- **DC Operations Problems** (Outs, Voids, Frozen Slots)
- **Outbound Capacity Constraints** (Shaving, Capping)
- **RDC Workload Bottlenecks**
- **TUP (Trailer Unload Prioritization)** performance

---

## 🚀 Features

### 📊 **Data Visualization**
- Interactive charts (Chart.js)
- OBSL miss breakdowns by reason/sub-reason
- TUP analysis with SLA tracking
- Store-level drill-downs
- Item-level detail modals with GLS pallet timeline

### 🔍 **Advanced Filtering**
- Date range selection (defaults to current Mon-Sun)
- DC number filtering (default: 6070)
- Miss Reason categories (DC Ops, Receipt Timing, etc.)
- Sub-Reason granularity (22+ options)
- GHD Type (Breakpack/Conveyable)

### 📦 **GLS Pallet Tracking**
- Automatic shipment timeline from BigQuery JSON
- Pallet event history (Receiving → Putaway → Ship)
- Function code mapping (e.g., 0201 = Receiving)
- Container ID tracking

### ⏱️ **SLA Analysis**
- Gate → Receiving hours
- Receiving → Putaway hours
- Gate → TUP declaration hours
- TUP → Received hours
- Putaway SLA violations highlighted

### 📤 **Export Capabilities**
- Export full dataset to CSV
- Save dashboard as PDF
- Export HTML reports

---

## 🏗️ Tech Stack

- **Backend:** FastAPI (Python 3.13)
- **Database:** Google BigQuery (no local DB needed!)
- **Frontend:** HTMX + Tailwind CSS
- **Charts:** Chart.js
- **Data Processing:** Pandas
- **Deployment:** Uvicorn (ASGI server)

---

## ⚙️ Setup

### **1. Clone Repository**
```bash
git clone https://github.com/gabe-sari/DC6070.git
cd DC6070
```

### **2. Create Virtual Environment**
```bash
uv venv
.venv\Scripts\activate  # Windows
# OR
source .venv/bin/activate  # Mac/Linux
```

### **3. Install Dependencies**
```bash
uv pip install -r requirements.txt --index-url https://pypi.ci.artifacts.walmart.com/artifactory/api/pypi/external-pypi/simple --allow-insecure-host pypi.ci.artifacts.walmart.com
```

### **4. Configure Environment**
Create `.env` file:
```env
DATA_SOURCE=bigquery
GOOGLE_APPLICATION_CREDENTIALS=path/to/service-account.json
BQ_BILLING_PROJECT=your-gcp-project
BQ_PROJECT=wmt-supply-chain-obsl
```

### **5. Run Server**
```bash
python main.py
```

Server starts on: **http://localhost:8000**

---

## 🎯 Usage

**Fetch BigQuery Data:**
1. Select **Start Date** and **End Date** (defaults to current week)
2. Enter **DC Number** (default: 6070)
3. *Optional:* Apply filters (Miss Reason, Sub-Reason, GHD Type)
4. Click **Fetch Data** (3-7 minutes for full week)

**Navigate Dashboard:**
- **Summary Tab:** Charts and aggregated metrics
- **Records Tab:** Sortable table with item-level data
- **Click Item #:** Opens detail modal with GLS timeline

**Speed Up Queries:**
- ✅ Use **Miss Reason** filter (80% faster)
- ✅ Use **Sub-Reason** filter (95% faster)
- ✅ Query **smaller date ranges** (2-3 days)

---

## 📊 Data Source

**BigQuery Table:**
```
wmt-supply-chain-obsl.us_supplychain_obsl_tables.obsl-rca-all-channels-hist
```

**Contains:**
- RCA (Root Cause Analysis) data
- PO (Purchase Order) data
- JSON fields (shipment_json, receiving_json)
- TUP (Trailer Unload Prioritization) data
- Timestamps (gate-in, receiving, putaway)

---

## 🌐 Network Access

**For Local Testing:**
- Server: `http://0.0.0.0:8000`
- Your PC: `http://10.154.65.57:8000/`
- Hostname: `http://dc0132310521251:8000/`

**Share with Coworkers:**
1. Both on **Walmart VPN/Eagle WiFi**
2. Add **Windows Firewall Rule:**
   ```powershell
   netsh advfirewall firewall add rule name="RDC Fill Rate Dashboard" dir=in action=allow protocol=TCP localport=8000
   ```
3. Share: `http://10.154.65.57:8000/`

---

## 📞 Contact

**Gabriel Sarinana Jr. (gsarina)**  
**DC 6070 - Shelby Wolfpack** 🐺

---

**Built with ❤️ for DC 6070 Operations**

## Usage

1. The app will automatically authenticate using your Sectoken
2. Select a date range (defaults to current week)
3. Apply filters (DC, GHD Type, Miss Reason)
4. View analytics, charts, and detailed data

## Architecture

```
rdc-fillrate-dashboard/
├── main.py                 # FastAPI application
├── api/
│   ├── gdp_client.py      # GDP API client
│   └── auth.py            # Authentication handler
├── models/
│   └── schemas.py         # Pydantic models
├── services/
│   ├── data_processor.py  # Data processing logic
│   └── sla_calculator.py  # SLA metrics calculation
├── static/
│   ├── css/
│   └── js/
└── templates/
    └── index.html         # Main dashboard
```

## Contributing

Built with 💙 by Code Puppy 🐶

---

## 🧰 Tools

One-off BigQuery exploration and validation scripts live in `tools/`. Run them from the repo root
(they load `.env` automatically), e.g. `python tools/test_bq_auth.py`. Historical notes are in `docs/archive/`.
