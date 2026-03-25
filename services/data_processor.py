"""Data processor for CSV files and API responses."""
import pandas as pd
import io
from typing import List, Optional
from models.schemas import FillRateRecord, DashboardResponse
from services.sla_calculator import SLACalculator
import logging

logger = logging.getLogger(__name__)


class DataProcessor:
    """Process fill rate data from CSV or API."""
    
    def __init__(self):
        self.sla_calculator = SLACalculator()
    
    def process_csv(self, csv_data: bytes) -> pd.DataFrame:
        """Process CSV data into DataFrame.
        
        Args:
            csv_data: CSV file content as bytes
        
        Returns:
            Pandas DataFrame
        """
        try:
            df = pd.read_csv(io.BytesIO(csv_data))
            logger.info(f"Loaded {len(df)} records from CSV")
            return df
        except Exception as e:
            logger.error(f"Error processing CSV: {e}")
            raise
    
    def process_csv_file(self, file_path: str) -> pd.DataFrame:
        """Process CSV file from disk.
        
        Args:
            file_path: Path to CSV file
        
        Returns:
            Pandas DataFrame
        """
        try:
            df = pd.read_csv(file_path)
            logger.info(f"Loaded {len(df)} records from {file_path}")
            return df
        except Exception as e:
            logger.error(f"Error reading CSV file: {e}")
            raise
    
    def filter_data(
        self,
        df: pd.DataFrame,
        ghd_type: Optional[str] = None,
        miss_reason: Optional[str] = None,
        miss_sub_reason: Optional[str] = None
    ) -> pd.DataFrame:
        """Filter DataFrame based on criteria.

        Gracefully skips filters for columns that don't exist in the DataFrame
        (e.g. GHD Type CD is not available from GDP API data).
        """
        filtered = df.copy()

        if ghd_type and "GHD Type CD" in filtered.columns:
            filtered = filtered[filtered["GHD Type CD"] == ghd_type]

        if miss_reason and "Miss Reason" in filtered.columns:
            filtered = filtered[filtered["Miss Reason"] == miss_reason]

        if miss_sub_reason and "Miss Sub Reason" in filtered.columns:
            # Case-insensitive match so "Putaway SLA" == "PUTAWAY SLA"
            filtered = filtered[
                filtered["Miss Sub Reason"].str.upper().str.strip()
                == miss_sub_reason.upper().strip()
            ]

        logger.info(
            f"Filtered {len(df):,} -> {len(filtered):,} records "
            f"(GHD={ghd_type}, Reason={miss_reason}, Sub={miss_sub_reason})"
        )
        return filtered
    
    def process_records(self, df: pd.DataFrame) -> List[FillRateRecord]:
        """Process DataFrame rows into FillRateRecord objects.
        
        Args:
            df: Input DataFrame
        
        Returns:
            List of processed FillRateRecord objects
        """
        records = []
        for _, row in df.iterrows():
            try:
                record = self.sla_calculator.process_record(row.to_dict())
                records.append(record)
            except Exception as e:
                logger.warning(f"Error processing record: {e}")
                continue
        
        logger.info(f"Processed {len(records)} records")
        return records
    
    def create_dashboard_response(
        self,
        records: List[FillRateRecord]
    ) -> DashboardResponse:
        """Create complete dashboard response.
        
        Args:
            records: List of processed records
        
        Returns:
            DashboardResponse with all metrics
        """
        summary = self.sla_calculator.calculate_summary(records)
        miss_breakdown = self.sla_calculator.get_miss_reason_breakdown(records)
        
        # Calculate GHD type breakdown
        ghd_breakdown = {}
        for record in records:
            ghd = record.ghd_type or "Unknown"
            ghd_breakdown[ghd] = ghd_breakdown.get(ghd, 0) + 1
        
        return DashboardResponse(
            summary=summary,
            records=records,
            miss_reason_breakdown=miss_breakdown,
            ghd_type_breakdown=ghd_breakdown
        )
    
    def process_df_to_dashboard(
        self,
        df: pd.DataFrame,
        ghd_type: Optional[str] = None,
        miss_reason: Optional[str] = None,
        miss_sub_reason: Optional[str] = None
    ) -> DashboardResponse:
        """Pipeline: DataFrame -> Dashboard (used for GDP API data)."""
        df = self.filter_data(df, ghd_type, miss_reason, miss_sub_reason)
        records = self.process_records(df)
        return self.create_dashboard_response(records)

    def process_csv_to_dashboard(
        self,
        csv_data: bytes,
        ghd_type: Optional[str] = None,
        miss_reason: Optional[str] = None,
        miss_sub_reason: Optional[str] = None
    ) -> DashboardResponse:
        """Complete pipeline: CSV -> Dashboard.
        
        Args:
            csv_data: CSV file content as bytes
            ghd_type: Optional GHD type filter
            miss_reason: Optional miss reason filter
            miss_sub_reason: Optional miss sub reason filter
        
        Returns:
            Complete DashboardResponse
        """
        df = self.process_csv(csv_data)
        df = self.filter_data(df, ghd_type, miss_reason, miss_sub_reason)
        records = self.process_records(df)
        return self.create_dashboard_response(records)
