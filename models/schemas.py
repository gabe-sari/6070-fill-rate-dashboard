"""Pydantic models for RDC Fill Rate Dashboard."""
from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, Field


class DateRangeRequest(BaseModel):
    """Request model for date range selection."""
    start_date: str = Field(..., description="Start date in YYYY-MM-DD format")
    end_date: str = Field(..., description="End date in YYYY-MM-DD format")
    dc_number: int = Field(default=6070, description="DC Number to filter")


class FilterRequest(BaseModel):
    """Request model for filtering data."""
    ghd_type: Optional[str] = Field(None, description="BREAKPACK or CONVEYABLE")
    miss_reason: Optional[str] = Field(None, description="Miss reason category")
    miss_sub_reason: Optional[str] = Field(None, description="Miss sub reason")


class FillRateRecord(BaseModel):
    """Model for a single fill rate record."""
    review_date: str
    item_number: str
    item_description: str
    obsl_miss: int
    miss_reason: Optional[str]
    miss_sub_reason: Optional[str]
    ghd_type: Optional[str]
    receiving_timestamp: Optional[str]
    gate_in_timestamp: Optional[str]
    putaway_timestamp: Optional[str]
    delivery_type: Optional[str]
    
    # Calculated fields
    gate_to_receiving_hours: Optional[float] = None
    receiving_to_putaway_hours: Optional[float] = None
    unload_sla_drop_miss: bool = False  # >48hrs
    unload_sla_live_miss: bool = False  # >4hrs
    putaway_sla_miss: bool = False  # >8hrs
    putaway_sla_hours_over: Optional[float] = None


class SLASummary(BaseModel):
    """Summary of SLA metrics."""
    total_records: int          # Count of exception rows (the real 'Total Misses')
    total_misses: int           # Count of exception rows (alias kept for compatibility)
    total_obsl_miss_units: int  # Sum of OBSL Miss column (units missed, not records)
    
    # Unload SLA
    unload_sla_drop_count: int
    unload_sla_live_count: int
    avg_gate_to_receiving_hours: Optional[float]
    
    # Putaway SLA
    putaway_sla_miss_count: int
    avg_putaway_sla_hours_over: Optional[float]
    avg_receiving_to_putaway_hours: Optional[float]
    
    # RDC Workload Not Complete
    rdc_workload_count: int
    avg_rdc_workload_hours_missed: Optional[float]
    
    # Breakdown by category
    dc_ops_count: int
    receipt_timing_count: int


class MissReasonBreakdown(BaseModel):
    """Breakdown of misses by reason."""
    reason: str
    count: int
    percentage: float


class DashboardResponse(BaseModel):
    """Complete dashboard response."""
    summary: SLASummary
    records: List[FillRateRecord]
    miss_reason_breakdown: List[MissReasonBreakdown]
    ghd_type_breakdown: dict
