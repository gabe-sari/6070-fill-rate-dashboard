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
    store_number: Optional[str] = None
    pack_type: Optional[str] = None
    week_start_date: Optional[str] = None
    delivery_id: Optional[str] = None      # Delivery Id – join key to AIS trailer lookup
    container_id: Optional[str] = None     # 10-digit GLS container tag (last 10 digits of extract_id from receivingJson)
    delivery_type: Optional[str]
    receiving_timestamp: Optional[str]
    gate_in_timestamp: Optional[str]
    putaway_timestamp: Optional[str]

    # Channel determines Unload SLA clock + threshold:
    #   ASSEMBLY → 72 hours from TUP Snapshot → Receiving
    #   STAPLE   → 48 hours from Gate In       → Receiving
    channel: Optional[str] = None
    unload_sla_drop_threshold: int = 48  # hours; 72 for Assembly, 48 for Staple

    # Calculated fields
    gate_to_receiving_hours: Optional[float] = None
    receiving_to_putaway_hours: Optional[float] = None
    unload_sla_drop_miss: bool = False   # GDP sub-reason driven
    unload_sla_live_miss: bool = False   # GDP sub-reason driven
    putaway_sla_miss: bool = False       # >8hrs receiving → putaway
    putaway_sla_hours_over: Optional[float] = None
    # Hrs past channel-specific SLA (Assembly: TUP→Rcv-72h / Staple: Gate→Rcv-48h)
    unload_drop_hours_over: Optional[float] = None
    unload_live_hours_over: Optional[float] = None

    # TUP (Trailer Unload Prioritization) fields
    tup_snapshot_ts: Optional[str] = None          # raw timestamp when TUP was declared
    gate_to_tup_hours: Optional[float] = None      # hours: gate-in → TUP declaration
    tup_to_received_hours: Optional[float] = None  # hours: TUP declaration → unload
    # None=no TUP declared, True=declared within 48h SLA, False=declared after 48h
    tup_declared_within_sla: Optional[bool] = None
    
    # JSON fields - GLS Pallet History and Receiving Details
    shipment_json: Optional[str] = None    # GLS pallet event history (ship unit tracking)
    receiving_json: Optional[str] = None   # Receiving details and extract IDs


class SLASummary(BaseModel):
    """Summary of SLA metrics."""
    total_records: int          # Count of exception rows (the real 'Total Misses')
    total_misses: int           # Count of exception rows (alias kept for compatibility)
    total_obsl_miss_units: int  # Sum of OBSL Miss column (units missed, not records)
    
    # Unload SLA — broken down by channel
    # Assembly: 72h from TUP Snapshot → Receiving
    # Staple:   48h from Gate In      → Receiving
    unload_sla_drop_count: int
    unload_sla_assembly_count: int = 0       # Assembly DROP misses
    unload_sla_staple_count: int = 0         # Staple   DROP misses
    unload_sla_live_count: int
    unload_sla_live_assembly_count: int = 0  # Assembly LIVE misses
    unload_sla_live_staple_count: int = 0    # Staple   LIVE misses
    avg_gate_to_receiving_hours: Optional[float]
    # Per-channel unload averages
    avg_assembly_tup_to_received: Optional[float] = None    # Assembly: avg TUP→Rcv hours
    avg_staple_gate_to_receiving: Optional[float] = None    # Staple:   avg Gate→Rcv hours
    avg_assembly_unload_hours_over: Optional[float] = None  # Assembly: avg hrs over 72h SLA
    avg_staple_unload_hours_over: Optional[float] = None    # Staple:   avg hrs over 48h SLA
    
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

    # TUP (Trailer Unload Prioritization) — relevant for Unload SLA Drop
    tup_flagged_within_sla: int = 0    # TUP declared within 48h of gate-in (DC knew, still missed)
    tup_flagged_after_sla: int = 0     # TUP declared after 48h window closed (declared too late)
    tup_not_flagged: int = 0           # No TUP declaration at all (system/HO gap)
    avg_gate_to_tup_hours: Optional[float] = None     # avg hours gate-in → TUP declared
    avg_tup_to_received_hours: Optional[float] = None # avg hours TUP declared → unloaded


class MissReasonBreakdown(BaseModel):
    """Breakdown of misses by reason."""
    reason: str
    count: int
    percentage: float


class DailyTrendPoint(BaseModel):
    """OBSL Miss Units + exception record count for a single review date."""
    date: str
    obsl_miss_units: int
    exception_count: int


class PutawaySLABucket(BaseModel):
    """Count of Putaway SLA misses within an hours-over-SLA bucket."""
    label: str           # e.g. "0–2 hrs"
    hours_min: float
    hours_max: float     # use float('inf') for the last bucket
    count: int
    obsl_miss_units: int


class DashboardResponse(BaseModel):
    """Complete dashboard response."""
    summary: SLASummary
    records: List[FillRateRecord]
    miss_reason_breakdown: List[MissReasonBreakdown]
    ghd_type_breakdown: dict
    daily_trend: List[DailyTrendPoint] = []
    putaway_sla_buckets: List[PutawaySLABucket] = []
    unload_drop_sla_buckets: List[PutawaySLABucket] = []       # combined (both channels)
    unload_drop_assembly_buckets: List[PutawaySLABucket] = []  # Assembly only (72h TUP)
    unload_drop_staple_buckets: List[PutawaySLABucket] = []    # Staple only  (48h Gate-In)
