"""RDC Fill Rate Dashboard - FastAPI Application."""
import os
import logging
from datetime import datetime
from typing import Optional

from fastapi import FastAPI, Request, HTTPException, UploadFile, File, Form
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from dotenv import load_dotenv

from api.gdp_client import GDPClient
from services.data_processor import DataProcessor
from models.schemas import DateRangeRequest, DashboardResponse

# Load environment variables
load_dotenv()

# Setup logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# Initialize FastAPI app
app = FastAPI(
    title="RDC Fill Rate Dashboard",
    description="Analyze RDC Fill Rate exceptions with SLA metrics",
    version="1.0.0"
)

# Mount static files
app.mount("/static", StaticFiles(directory="static"), name="static")

# Setup templates
templates = Jinja2Templates(directory="templates")

# Initialize services
data_processor = DataProcessor()
gdp_client = None

try:
    gdp_client = GDPClient()
    logger.info("GDP Client initialized successfully")
except ValueError as e:
    logger.warning(f"GDP Client not initialized: {e}")
    logger.warning("CSV upload will still work, but GDP integration requires SECTOKEN")


@app.get("/", response_class=HTMLResponse)
async def root(request: Request):
    """Render main dashboard page."""
    return templates.TemplateResponse(
        "index.html",
        {
            "request": request,
            "has_gdp_client": gdp_client is not None
        }
    )


@app.get("/test", response_class=HTMLResponse)
async def test_page(request: Request):
    """Test page for debugging file upload."""
    return templates.TemplateResponse("test.html", {"request": request})


@app.get("/simple", response_class=HTMLResponse)
async def simple_page(request: Request):
    """Super simple upload page."""
    return templates.TemplateResponse("simple.html", {"request": request})


@app.post("/api/upload-csv", response_class=HTMLResponse)
async def upload_csv(
    request: Request,
    file: UploadFile = File(...),
    ghd_type: Optional[str] = Form(None),
    miss_reason: Optional[str] = Form(None),
    miss_sub_reason: Optional[str] = Form(None)
):
    """Upload and process CSV file."""
    try:
        # Read file contents
        contents = await file.read()
        
        # Process CSV
        dashboard = data_processor.process_csv_to_dashboard(
            contents,
            ghd_type=ghd_type if ghd_type else None,
            miss_reason=miss_reason if miss_reason else None,
            miss_sub_reason=miss_sub_reason if miss_sub_reason else None
        )
        
        # Return rendered template with embedded data
        return templates.TemplateResponse(
            "dashboard.html",
            {
                "request": request,
                "data": dashboard.model_dump()
            }
        )
    
    except Exception as e:
        logger.error(f"Error processing CSV upload: {e}")
        return HTMLResponse(
            content=f'<div class="bg-walmart-red-10 border border-walmart-red-100 rounded-lg p-4 text-walmart-red-100">Error: {str(e)}</div>',
            status_code=500
        )


@app.post("/api/fetch-gdp", response_class=HTMLResponse)
async def fetch_from_gdp(
    request: Request,
    start_date: str = Form(...),
    end_date: str = Form(...),
    dc_number: int = Form(6070),
    ghd_type: Optional[str] = Form(None),
    miss_reason: Optional[str] = Form(None),
    miss_sub_reason: Optional[str] = Form(None)
):
    """Fetch data from GDP API."""
    if not gdp_client:
        return HTMLResponse(
            content='<div class="bg-walmart-red-10 border border-walmart-red-100 rounded-lg p-4 text-walmart-red-100">GDP Client not configured. Please set SECTOKEN in .env file.</div>',
            status_code=503
        )
    
    try:
        # Fetch CSV data from GDP
        csv_data = await gdp_client.download_csv(start_date, end_date, dc_number)
        
        # Process the data
        dashboard = data_processor.process_csv_to_dashboard(
            csv_data,
            ghd_type=ghd_type if ghd_type else None,
            miss_reason=miss_reason if miss_reason else None,
            miss_sub_reason=miss_sub_reason if miss_sub_reason else None
        )
        
        # Return rendered template with embedded data
        return templates.TemplateResponse(
            "dashboard.html",
            {
                "request": request,
                "data": dashboard.model_dump()
            }
        )
    
    except Exception as e:
        logger.error(f"Error fetching from GDP: {e}")
        return HTMLResponse(
            content=f'<div class="bg-walmart-red-10 border border-walmart-red-100 rounded-lg p-4 text-walmart-red-100">Error: {str(e)}</div>',
            status_code=500
        )


@app.get("/api/health")
async def health_check():
    """Health check endpoint."""
    return {
        "status": "healthy",
        "gdp_configured": gdp_client is not None,
        "timestamp": datetime.now().isoformat()
    }


@app.get("/api/filters")
async def get_filter_options():
    """Get available filter options."""
    return {
        "ghd_types": ["BREAKPACK", "CONVEYABLE"],
        "miss_reasons": [
            "DC OPS",
            "RDC WORKLOAD NOT COMPLETE",
            "RECEIPT TIMING"
        ],
        "miss_sub_reasons": [
            "Frozen Slot",
            "RDC Voids",
            "RDC WORKLOAD NOT COMPLETE",
            "Putaway SLA",
            "Unload SLA Drop",
            "Unload SLA Live"
        ]
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "main:app",
        host="0.0.0.0",
        port=8000,
        reload=True
    )
