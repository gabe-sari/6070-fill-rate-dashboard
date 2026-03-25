"""GDP API Client for fetching RDC Fill Rate data."""
import httpx
import os
from typing import Optional, Dict, Any, List
from datetime import datetime, timedelta
import logging

logger = logging.getLogger(__name__)


class GDPClient:
    """Client for interacting with GDP API."""
    
    def __init__(self, sectoken: Optional[str] = None):
        """Initialize GDP client with authentication token.
        
        Args:
            sectoken: Walmart SSO security token from browser session
        """
        self.sectoken = sectoken or os.getenv("SSOTOKEN")
        if not self.sectoken:
            raise ValueError(
                "Ssotoken is required. Set SSOTOKEN environment variable or pass it directly."
            )
        
        self.base_url = os.getenv(
            "GDP_API_BASE_URL", 
            "https://api.obsl.walmart.com/obsl/api"
        )
        self.download_url = os.getenv(
            "GDP_DOWNLOAD_URL",
            "https://api.obsl.walmart.com/obsl/api/download/downloadStaticDataFile"
        )
        
        self.headers = {
            "authority": "api.obsl.walmart.com",
            "accept": "*/*",
            "accept-encoding": "gzip, deflate, br, zstd",
            "accept-language": "en-US,en;q=0.9",
            "content-type": "application/json",
            "origin": "https://gdp.walmart.com",
            "referer": "https://gdp.walmart.com/",
            "sec-fetch-dest": "empty",
            "sec-fetch-mode": "cors",
            "sec-fetch-site": "same-site",
            "ssotoken": self.sectoken,
        }
    
    def get_current_week_dates(self) -> tuple[str, str]:
        """Get current week's start and end dates.
        
        Returns:
            Tuple of (start_date, end_date) in YYYY-MM-DD format
        """
        today = datetime.now()
        # Get Monday of current week
        start_of_week = today - timedelta(days=today.weekday())
        end_of_week = start_of_week + timedelta(days=6)
        
        return (
            start_of_week.strftime("%Y-%m-%d"),
            end_of_week.strftime("%Y-%m-%d")
        )
    
    def build_query_payload(
        self,
        start_date: str,
        end_date: str,
        dc_number: int = 6070,
        view: str = "RDC"
    ) -> Dict[str, Any]:
        """Build the GraphQL-style query payload for GDP API.
        
        Args:
            start_date: Start date in YYYY-MM-DD format
            end_date: End date in YYYY-MM-DD format
            dc_number: DC number to filter (default 6070)
            view: View type (default "RDC")
        
        Returns:
            Payload dictionary for API request
        """
        return {
            "view": view,
            "globalFilter": {
                "reviewDate": [start_date, end_date],
                "dcRegion": [],
                "dcType": [],
                "departmentNumber": [],
                "homeDc": [],
                "itemNumber": [],
                "missGroup": [],
                "missGroupMetric": [{"label": "DC Fill Rate", "value": "DC"}],
                "missReason": [],
                "missSubReason": [],
                "network": [],
                "originDc": [],
                "originDcNbr": [],
                "originType": [],
                "packType": [],
                "prelabelledFlag": [],
                "reviewDate": [start_date, end_date],
                "sku": [],
                "scoreType": [],
                "storeFormat": [],
                "storeMarket": [],
                "storeNumber": [],
                "storeRegion": [],
                "storeState": [],
                "vendorNumber": [],
                "whseradDesc": [],
                "catalogItemId": [],
                "chamber": [],
                "channel": [],
                "dcNumber": [{"label": str(dc_number), "value": dc_number}],
                "dcRegion": [],
                "dcType": [],
            },
            "additionalFilter": {
                "storeNumber": None,
                "dcNumber": None,
                "reviewDate": None,
                "week": None,
                "month": None,
                "missGroup": None,
                "missGroup": None,
                "month": None,
                "reviewDate": None,
                "storeNumber": None,
                "week": None
            },
            "tableRequest": {
                "sortKey": "",
                "sortDirection": "ASC",
                "pageNo": 1,
                "rowsPerPage": 100,
                "searchFilter": []
            }
        }
    
    async def fetch_data(
        self,
        start_date: str,
        end_date: str,
        dc_number: int = 6070
    ) -> Dict[str, Any]:
        """Fetch data from GDP API.
        
        Args:
            start_date: Start date in YYYY-MM-DD format
            end_date: End date in YYYY-MM-DD format
            dc_number: DC number to filter
        
        Returns:
            API response as dictionary
        """
        payload = self.build_query_payload(start_date, end_date, dc_number)
        
        async with httpx.AsyncClient(timeout=30.0) as client:
            try:
                response = await client.post(
                    self.base_url,
                    json=payload,
                    headers=self.headers
                )
                response.raise_for_status()
                return response.json()
            except httpx.HTTPError as e:
                logger.error(f"Error fetching data from GDP: {e}")
                raise
    
    async def download_csv(
        self,
        start_date: str,
        end_date: str,
        dc_number: int = 6070
    ) -> bytes:
        """Download CSV data from GDP API.
        
        Args:
            start_date: Start date in YYYY-MM-DD format
            end_date: End date in YYYY-MM-DD format
            dc_number: DC number to filter
        
        Returns:
            CSV data as bytes
        """
        # First, need to set up the filter state with regular API call
        await self.fetch_data(start_date, end_date, dc_number)
        
        # Then download the CSV
        async with httpx.AsyncClient(timeout=60.0) as client:
            try:
                response = await client.post(
                    self.download_url,
                    headers=self.headers
                )
                response.raise_for_status()
                return response.content
            except httpx.HTTPError as e:
                logger.error(f"Error downloading CSV from GDP: {e}")
                raise
