"""Data processor for CSV files and API responses."""
import pandas as pd
import io
from typing import List, Optional
from models.schemas import (FillRateRecord, DashboardResponse,
                            DailyTrendPoint, PutawaySLABucket)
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
            # Case-insensitive match so "Putaway SLA" == "PUTAWAY SLA".
            before = len(filtered)
            sub_upper = miss_sub_reason.upper().strip()
            mask_sub = (
                filtered["Miss Sub Reason"].str.upper().str.strip() == sub_upper
            )

            if sub_upper == "PUTAWAY SLA" and "Miss Reason" in filtered.columns:
                # RECEIPT CAPACITY is how some DCs (e.g. 6040) label putaway
                # misses — they have no "PUTAWAY SLA" sub-reason at all under
                # RECEIPT TIMING.  Use RECEIPT CAPACITY rows only as a fallback
                # when the DC has zero native PUTAWAY SLA rows, so we never
                # contaminate DCs (like 6070) that have both categories.
                if not mask_sub.any():
                    mask_sub = (
                        filtered["Miss Reason"].str.upper().str.strip()
                        == "RECEIPT CAPACITY"
                    )
                    logger.info(
                        "No PUTAWAY SLA sub-reason rows found — "
                        "falling back to RECEIPT CAPACITY rows for this DC."
                    )

            filtered = filtered[mask_sub]
            # If the filter still wiped everything, log actual unique values
            if len(filtered) == 0 and before > 0:
                unique_subs = (
                    df["Miss Sub Reason"]
                    .dropna()
                    .str.upper()
                    .str.strip()
                    .unique()
                    .tolist()
                )
                logger.warning(
                    f"Sub-reason '{miss_sub_reason}' matched 0 of {before:,} rows. "
                    f"Actual sub-reasons in this data: {unique_subs}"
                )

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
    
    def _build_daily_trend(
        self,
        records: List[FillRateRecord]
    ) -> List["DailyTrendPoint"]:
        """Aggregate OBSL Miss Units and exception count by review date."""
        from models.schemas import DailyTrendPoint
        day_map: dict = {}
        for r in records:
            d = r.review_date or "Unknown"
            if d not in day_map:
                day_map[d] = {"obsl_miss_units": 0, "exception_count": 0}
            day_map[d]["obsl_miss_units"] += r.obsl_miss
            day_map[d]["exception_count"] += 1
        return [
            DailyTrendPoint(
                date=date,
                obsl_miss_units=vals["obsl_miss_units"],
                exception_count=vals["exception_count"],
            )
            for date, vals in sorted(day_map.items())
        ]

    # Unload SLA Drop hours-over buckets (hours past the 48-hr deadline)
    _UNLOAD_DROP_BUCKETS = [
        ("0\u201312 hrs",   0,   12),
        ("12\u201324 hrs",  12,  24),
        ("24\u201348 hrs",  24,  48),
        ("48\u201372 hrs",  48,  72),
        ("72\u2013120 hrs", 72, 120),
        ("120+ hrs",      120, float("inf")),
    ]

    def _build_unload_drop_sla_buckets(
        self,
        records: List[FillRateRecord],
        channel: str = None,          # None=all, 'ASSEMBLY', 'STAPLE'
    ) -> List["PutawaySLABucket"]:
        """Bucket Unload SLA Drop misses by hours over channel deadline.

        Assembly: hours over 72h (TUP Snapshot -> Receiving)
        Staple:   hours over 48h (Gate In -> Receiving)
        channel=None aggregates both.
        """
        buckets = [
            {"label": lbl, "hours_min": lo, "hours_max": hi,
             "count": 0, "obsl_miss_units": 0}
            for lbl, lo, hi in self._UNLOAD_DROP_BUCKETS
        ]
        for r in records:
            if not r.unload_sla_drop_miss or r.unload_drop_hours_over is None:
                continue
            if channel and (r.channel or '').upper() != channel.upper():
                continue
            hrs = r.unload_drop_hours_over
            for b in buckets:
                if b["hours_min"] <= hrs < b["hours_max"]:
                    b["count"] += 1
                    b["obsl_miss_units"] += r.obsl_miss
                    break
        return [PutawaySLABucket(**b) for b in buckets]

    # Putaway SLA hours-over buckets definition
    _PUTAWAY_BUCKETS = [
        ("0\u20132 hrs",   0,   2),
        ("2\u20134 hrs",   2,   4),
        ("4\u20138 hrs",   4,   8),
        ("8\u201312 hrs",  8,  12),
        ("12\u201324 hrs", 12, 24),
        ("24+ hrs",       24, float("inf")),
    ]

    def _build_putaway_sla_buckets(
        self,
        records: List[FillRateRecord]
    ) -> List["PutawaySLABucket"]:
        """Bucket Putaway SLA misses by hours over the 8-hr deadline."""
        from models.schemas import PutawaySLABucket
        buckets = [
            {"label": lbl, "hours_min": lo, "hours_max": hi,
             "count": 0, "obsl_miss_units": 0}
            for lbl, lo, hi in self._PUTAWAY_BUCKETS
        ]
        for r in records:
            if not r.putaway_sla_miss or r.putaway_sla_hours_over is None:
                continue
            hrs = r.putaway_sla_hours_over
            for b in buckets:
                if b["hours_min"] <= hrs < b["hours_max"]:
                    b["count"] += 1
                    b["obsl_miss_units"] += r.obsl_miss
                    break
        return [
            PutawaySLABucket(**b)
            for b in buckets
        ]

    def create_dashboard_response(
        self,
        records: List[FillRateRecord]
    ) -> DashboardResponse:
        """Create complete dashboard response with all metrics and charts."""
        summary         = self.sla_calculator.calculate_summary(records)
        miss_breakdown  = self.sla_calculator.get_miss_reason_breakdown(records)
        daily_trend     = self._build_daily_trend(records)
        putaway_buckets = self._build_putaway_sla_buckets(records)
        unload_buckets          = self._build_unload_drop_sla_buckets(records)
        unload_assembly_buckets = self._build_unload_drop_sla_buckets(records, channel='ASSEMBLY')
        unload_staple_buckets   = self._build_unload_drop_sla_buckets(records, channel='STAPLE')

        ghd_breakdown: dict = {}
        for record in records:
            ghd = record.ghd_type or "Unknown"
            ghd_breakdown[ghd] = ghd_breakdown.get(ghd, 0) + 1

        return DashboardResponse(
            summary=summary,
            records=records,
            miss_reason_breakdown=miss_breakdown,
            ghd_type_breakdown=ghd_breakdown,
            daily_trend=daily_trend,
            putaway_sla_buckets=putaway_buckets,
            unload_drop_sla_buckets=unload_buckets,
            unload_drop_assembly_buckets=unload_assembly_buckets,
            unload_drop_staple_buckets=unload_staple_buckets,
        )
    
    def deduplicate_api_df(self, df: pd.DataFrame) -> pd.DataFrame:
        """Remove duplicate rows that the GDP GraphQL API returns.

        The GDP API returns one row per PO / load / delivery record. When
        multiple POs served the same item to the same store on the same date,
        each gets its own row — inflating counts and OBSL Miss sums. The GDP
        site's CSV export aggregates these automatically; we must do the same.

        Dedup key: Review Date + DC Number + Item Number + Store Number
        Aggregation:
          - OBSL Miss  : summed   (additive quantity)
          - timestamps : first non-null value kept
          - everything else: first value kept (miss reason, sub reason, etc.)
        """
        key_cols = [c for c in ["Review Date", "DC Number", "Item Number", "Store Number"]
                    if c in df.columns]
        if not key_cols or len(df) == 0:
            return df

        before = len(df)

        # Columns we'll sum across duplicates
        sum_cols = [c for c in ["OBSL Miss"] if c in df.columns]

        # Timestamp columns — keep first non-null
        ts_cols = [c for c in [
            "Del Gate In Timestamp", "Receiving Timestamp",
            "Putaway Timestamp", "Tup Snapshot Ts",
        ] if c in df.columns]

        # Everything else: take first row in each group
        other_cols = [c for c in df.columns
                      if c not in key_cols + sum_cols + ts_cols]

        agg: dict = {}
        for c in sum_cols:
            agg[c] = "sum"
        for c in ts_cols:
            agg[c] = "first"
        for c in other_cols:
            agg[c] = "first"

        deduped = df.groupby(key_cols, sort=False, dropna=False).agg(agg).reset_index()
        after = len(deduped)

        if before != after:
            logger.info(
                f"Deduplication: {before:,} -> {after:,} rows "
                f"(removed {before - after:,} duplicate API rows)"
            )
        return deduped

    def process_df_to_dashboard(
        self,
        df: pd.DataFrame,
        ghd_type: Optional[str] = None,
        miss_reason: Optional[str] = None,
        miss_sub_reason: Optional[str] = None
    ) -> DashboardResponse:
        """Pipeline: DataFrame -> Dashboard (used for GDP API data)."""
        df = self.deduplicate_api_df(df)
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
