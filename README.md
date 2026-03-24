# RDC Fill Rate Dashboard

🐶 **A comprehensive dashboard for analyzing RDC Fill Rate exceptions from GDP (Global Data Platform)**

## Features

- 📊 **Direct GDP Integration**: Pull data directly from GDP API without CSV uploads
- 📅 **Date Range Selection**: Weekly default view with custom date range support
- 🔍 **Advanced Filtering**: Filter by DC Number, GHD Type, Miss Reason Category
- 📈 **SLA Analytics**: 
  - Unload SLA Drop (>48hrs)
  - Unload SLA Live (>4hrs)
  - Putaway SLA (>8hrs)
- 📉 **Visual Insights**: Charts and graphs showing trends and patterns
- 🎯 **Summary Statistics**: Total misses, breakdown by reason, average gaps

## Tech Stack

- **Backend**: FastAPI (Python)
- **Frontend**: HTMX + Tailwind CSS + Chart.js
- **Data**: SQLite for caching
- **Authentication**: Walmart SSO (Sectoken)

## Setup

1. **Create virtual environment**:
   ```bash
   uv venv
   ```

2. **Activate environment**:
   ```bash
   # Windows
   .venv\Scripts\activate
   ```

3. **Install dependencies**:
   ```bash
   uv pip install -r requirements.txt --index-url https://pypi.ci.artifacts.walmart.com/artifactory/api/pypi/external-pypi/simple --allow-insecure-host pypi.ci.artifacts.walmart.com
   ```

4. **Configure environment** (create `.env` file):
   ```
   SECTOKEN=your_sectoken_here
   DC_NUMBER=6070
   ```

5. **Run the app**:
   ```bash
   uvicorn main:app --reload --port 8000
   ```

6. **Open in browser**:
   ```
   http://localhost:8000
   ```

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
