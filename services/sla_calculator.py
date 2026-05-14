"""SLA Calculator for RDC Fill Rate metrics."""
import re
from datetime import datetime
from typing import Optional, List
import pandas as pd
from models.schemas import FillRateRecord, SLASummary, MissReasonBreakdown
import logging

logger = logging.getLogger(__name__)


class SLACalculator:
    """Calculate SLA metrics for fill rate data."""
    
    # SLA thresholds in hours
    UNLOAD_SLA_ASSEMBLY_HOURS = 72   # Assembly items: 72-hr gate-in → receiving SLA
    UNLOAD_SLA_STAPLE_HOURS   = 48   # Staple items:   48-hr gate-in → receiving SLA
    UNLOAD_SLA_DROP_HOURS     = 48   # legacy alias (Staple default)
    UNLOAD_SLA_LIVE_HOURS     = 4
    PUTAWAY_SLA_HOURS         = 8
    
    @staticmethod
    def parse_timestamp(ts: Optional[str]) -> Optional[datetime]:
        """Parse timestamp string to datetime object.
        
        Args:
            ts: Timestamp string in format 'MM/DD/YYYY HH:MM' or None
        
        Returns:
            Parsed datetime or None
        """
        if not ts or pd.isna(ts):
            return None
        
        try:
            # Handle format: '3/18/2026 18:18'
            return datetime.strptime(ts, "%m/%d/%Y %H:%M")
        except ValueError:
            try:
                # Try alternative format
                return datetime.strptime(ts, "%Y-%m-%d %H:%M:%S")
            except ValueError:
                logger.warning(f"Could not parse timestamp: {ts}")
                return None
    
    @staticmethod
    def calculate_hours_diff(
        start: Optional[datetime],
        end: Optional[datetime]
    ) -> Optional[float]:
        """Calculate hours difference between two timestamps.
        
        Args:
            start: Start timestamp
            end: End timestamp
        
        Returns:
            Hours difference or None if either timestamp is None
        """
        if not start or not end:
            return None
        
        diff = end - start
        return diff.total_seconds() / 3600  # Convert to hours
    
    # Canonical Miss Sub Reason values from GDP (column AM)
    SUB_REASON_PUTAWAY = "PUTAWAY SLA"
    SUB_REASON_UNLOAD_DROP = "UNLOAD SLA DROP"
    SUB_REASON_UNLOAD_LIVE = "UNLOAD SLA LIVE"

    def process_record(self, row: dict) -> FillRateRecord:
        """Process a single row and calculate SLA metrics.

        SLA miss flags come directly from GDP's Miss Sub Reason column (AM)
        so our counts always match what GDP reports.
        Timestamps are still used for timing averages only.

        Args:
            row: Dictionary containing row data

        Returns:
            Processed FillRateRecord with calculated metrics
        """
        import pandas as pd

        def clean_value(val):
            if val is None:
                return None
            try:
                if pd.isna(val):
                    return None
            except (TypeError, ValueError):
                pass
            return str(val) if not isinstance(val, str) else val

        # --- Timestamps (used for timing averages) ---
        gate_in   = self.parse_timestamp(clean_value(row.get("Del Gate In Timestamp")))
        receiving = self.parse_timestamp(clean_value(row.get("Receiving Timestamp")))
        putaway   = self.parse_timestamp(clean_value(row.get("Putaway Timestamp")))
        tup_ts    = self.parse_timestamp(clean_value(row.get("Tup Snapshot Ts")))

        gate_to_receiving_hours    = self.calculate_hours_diff(gate_in, receiving)
        receiving_to_putaway_hours = self.calculate_hours_diff(receiving, putaway)

        # --- TUP calculations ---
        # gate_to_tup: hours from trailer arrival to TUP declaration
        #   positive = TUP declared after gate-in (normal)
        #   negative = TUP pre-declared before trailer arrived (rare)
        gate_to_tup_hours     = self.calculate_hours_diff(gate_in, tup_ts) if tup_ts else None
        tup_to_received_hours = self.calculate_hours_diff(tup_ts, receiving) if tup_ts else None

        # --- Channel (Assembly=72h SLA / Staple=48h SLA) ---
        channel = (clean_value(row.get("Channel")) or "").upper().strip()
        unload_sla_hours = (
            self.UNLOAD_SLA_ASSEMBLY_HOURS
            if channel == "ASSEMBLY"
            else self.UNLOAD_SLA_STAPLE_HOURS
        )

        # Was TUP declared before the channel-specific SLA window closed?
        # None = no TUP at all, True = within window, False = after window (too late)
        if tup_ts is None:
            tup_declared_within_sla = None
        elif gate_to_tup_hours is not None:
            tup_declared_within_sla = gate_to_tup_hours <= unload_sla_hours
        else:
            tup_declared_within_sla = None

        # --- SLA miss flags driven by GDP's Miss Sub Reason (column AM) ---
        miss_sub_reason = clean_value(row.get("Miss Sub Reason")) or ""
        sub_upper = miss_sub_reason.upper().strip()

        unload_sla_drop_miss = sub_upper == self.SUB_REASON_UNLOAD_DROP
        unload_sla_live_miss = sub_upper == self.SUB_REASON_UNLOAD_LIVE
        # RECEIPT CAPACITY is how some DCs (e.g. 6040) label putaway misses
        miss_reason_upper = (clean_value(row.get("Miss Reason")) or "").upper().strip()
        putaway_sla_miss  = (
            sub_upper == self.SUB_REASON_PUTAWAY
            or miss_reason_upper == "RECEIPT CAPACITY"
        )

        # Hours over the 8-hr Putaway SLA (for avg calc)
        putaway_sla_hours_over = None
        if putaway_sla_miss and receiving_to_putaway_hours is not None:
            over = receiving_to_putaway_hours - self.PUTAWAY_SLA_HOURS
            putaway_sla_hours_over = over if over > 0 else None

        # Hours over the channel-specific Unload SLA
        # Assembly: clock = TUP Snapshot → Receiving, threshold = 72h
        # Staple:   clock = Gate In      → Receiving, threshold = 48h
        def _unload_hours_over(is_miss: bool) -> Optional[float]:
            if not is_miss:
                return None
            if channel == "ASSEMBLY":
                if tup_to_received_hours is None:
                    return None
                over = tup_to_received_hours - self.UNLOAD_SLA_ASSEMBLY_HOURS
            else:
                if gate_to_receiving_hours is None:
                    return None
                over = gate_to_receiving_hours - self.UNLOAD_SLA_STAPLE_HOURS
            return over if over > 0 else None

        unload_drop_hours_over = _unload_hours_over(unload_sla_drop_miss)
        unload_live_hours_over = _unload_hours_over(unload_sla_live_miss)

        delivery_type = clean_value(row.get("Delivery Type Code"))
        # Normalise channel to title-case for display (ASSEMBLY -> Assembly)
        channel_display = channel.title() if channel else None

        # Delivery Id — normalize float-ish strings ("38843501.0" → "38843501")
        delivery_id_raw = row.get("Delivery Id")
        if delivery_id_raw is not None and str(delivery_id_raw).strip() not in ("", "nan", "None"):
            try:
                int_val = int(float(str(delivery_id_raw)))
                delivery_id = str(int_val) if int_val != 0 else None
            except (ValueError, TypeError):
                delivery_id = str(delivery_id_raw).strip() or None
        else:
            delivery_id = None

        # Container ID for GLS Move Management lookup.
        # GDP's receivingJson contains an extract_id like "6070-009787566886";
        # the last 10 digits are the GLS container tag ID ("9787566886").
        # Fall back to shipmentJson for older exports that lack receivingJson.
        container_id = None
        for json_col in ("Receiving JSON", "receivingJson", "Shipment JSON", "shipmentJson"):
            raw_json = clean_value(row.get(json_col))
            if not raw_json:
                continue
            # It may be a raw JSON string or already a plain extract_id value.
            import json as _json
            try:
                parsed = _json.loads(raw_json)
                extract_id = str(parsed.get("extract_id") or "").strip()
            except Exception:
                # Not JSON — treat the raw value itself as the extract_id candidate.
                extract_id = raw_json.strip()
            if extract_id:
                # Strip any prefix like "6070-00" and keep the last 10 digits.
                digits_only = re.sub(r'[^0-9]', '', extract_id)
                if len(digits_only) >= 10:
                    container_id = digits_only[-10:]
            if container_id:
                break

        return FillRateRecord(
            review_date=str(row.get("Review Date", "")),
            item_number=str(row.get("Item Number", "")),
            item_description=str(row.get("Item Description", "")),
            obsl_miss=int(row.get("OBSL Miss", 0) or 0),
            miss_reason=clean_value(row.get("Miss Reason")),
            miss_sub_reason=miss_sub_reason or None,
            ghd_type=clean_value(row.get("GHD Type CD")),
            store_number=clean_value(row.get("Store Number")),
            pack_type=clean_value(row.get("Pack Type")),
            week_start_date=clean_value(row.get("Week Start Date")),
            delivery_id=delivery_id,
            container_id=container_id,
            delivery_type=delivery_type,
            channel=channel_display,
            unload_sla_drop_threshold=unload_sla_hours,
            receiving_timestamp=clean_value(row.get("Receiving Timestamp")),
            gate_in_timestamp=clean_value(row.get("Del Gate In Timestamp")),
            putaway_timestamp=clean_value(row.get("Putaway Timestamp")),
            gate_to_receiving_hours=gate_to_receiving_hours,
            receiving_to_putaway_hours=receiving_to_putaway_hours,
            unload_sla_drop_miss=unload_sla_drop_miss,
            unload_sla_live_miss=unload_sla_live_miss,
            putaway_sla_miss=putaway_sla_miss,
            putaway_sla_hours_over=putaway_sla_hours_over,
            unload_drop_hours_over=unload_drop_hours_over,
            unload_live_hours_over=unload_live_hours_over,
            tup_snapshot_ts=clean_value(row.get("Tup Snapshot Ts")),
            gate_to_tup_hours=gate_to_tup_hours,
            tup_to_received_hours=tup_to_received_hours,
            tup_declared_within_sla=tup_declared_within_sla,
            # JSON fields - GLS Pallet History and Receiving Details
            shipment_json=clean_value(row.get("Shipment JSON")),
            receiving_json=clean_value(row.get("Receiving JSON")),
        )
    
    def calculate_summary(
        self,
        records: List[FillRateRecord]
    ) -> SLASummary:
        """Calculate summary statistics from records.
        
        Args:
            records: List of processed fill rate records
        
        Returns:
            SLASummary with aggregated metrics
        """
        if not records:
            return SLASummary(
                total_records=0, total_misses=0, total_obsl_miss_units=0,
                unload_sla_drop_count=0, unload_sla_assembly_count=0,
                unload_sla_staple_count=0, unload_sla_live_count=0,
                unload_sla_live_assembly_count=0, unload_sla_live_staple_count=0,
                avg_gate_to_receiving_hours=None,
                avg_assembly_tup_to_received=None, avg_staple_gate_to_receiving=None,
                avg_assembly_unload_hours_over=None, avg_staple_unload_hours_over=None,
                putaway_sla_miss_count=0, avg_putaway_sla_hours_over=None,
                avg_receiving_to_putaway_hours=None,
                rdc_workload_count=0, avg_rdc_workload_hours_missed=None,
                dc_ops_count=0, receipt_timing_count=0,
                tup_flagged_within_sla=0, tup_flagged_after_sla=0,
                tup_not_flagged=0, avg_gate_to_tup_hours=None,
                avg_tup_to_received_hours=None,
            )
        
        total_records = len(records)
        total_obsl_miss_units = sum(r.obsl_miss for r in records)
        total_misses = total_records  # Each row IS a miss exception record
        
        # Count SLA misses
        unload_sla_drop_count  = sum(1 for r in records if r.unload_sla_drop_miss)
        unload_sla_assembly_count = sum(
            1 for r in records
            if r.unload_sla_drop_miss and (r.channel or '').upper() == 'ASSEMBLY'
        )
        unload_sla_staple_count = sum(
            1 for r in records
            if r.unload_sla_drop_miss and (r.channel or '').upper() == 'STAPLE'
        )
        unload_sla_live_count = sum(1 for r in records if r.unload_sla_live_miss)
        unload_sla_live_assembly_count = sum(
            1 for r in records
            if r.unload_sla_live_miss and (r.channel or '').upper() == 'ASSEMBLY'
        )
        unload_sla_live_staple_count = sum(
            1 for r in records
            if r.unload_sla_live_miss and (r.channel or '').upper() == 'STAPLE'
        )
        putaway_sla_miss_count = sum(1 for r in records if r.putaway_sla_miss)

        # Per-channel unload averages (drop + live combined)
        def _avg(vals):
            return sum(vals) / len(vals) if vals else None

        assembly_unload_recs = [
            r for r in records
            if (r.unload_sla_drop_miss or r.unload_sla_live_miss)
            and (r.channel or '').upper() == 'ASSEMBLY'
        ]
        staple_unload_recs = [
            r for r in records
            if (r.unload_sla_drop_miss or r.unload_sla_live_miss)
            and (r.channel or '').upper() == 'STAPLE'
        ]
        avg_assembly_tup_to_received = _avg(
            [r.tup_to_received_hours for r in assembly_unload_recs
             if r.tup_to_received_hours is not None]
        )
        avg_staple_gate_to_receiving = _avg(
            [r.gate_to_receiving_hours for r in staple_unload_recs
             if r.gate_to_receiving_hours is not None]
        )
        assembly_over_vals = [
            v for r in assembly_unload_recs
            for v in [r.unload_drop_hours_over, r.unload_live_hours_over]
            if v is not None
        ]
        staple_over_vals = [
            v for r in staple_unload_recs
            for v in [r.unload_drop_hours_over, r.unload_live_hours_over]
            if v is not None
        ]
        avg_assembly_unload_hours_over = _avg(assembly_over_vals)
        avg_staple_unload_hours_over   = _avg(staple_over_vals)
        
        # Calculate averages
        gate_to_receiving_times = [
            r.gate_to_receiving_hours for r in records 
            if r.gate_to_receiving_hours is not None
        ]
        avg_gate_to_receiving = (
            sum(gate_to_receiving_times) / len(gate_to_receiving_times)
            if gate_to_receiving_times else None
        )
        
        receiving_to_putaway_times = [
            r.receiving_to_putaway_hours for r in records
            if r.receiving_to_putaway_hours is not None
        ]
        avg_receiving_to_putaway = (
            sum(receiving_to_putaway_times) / len(receiving_to_putaway_times)
            if receiving_to_putaway_times else None
        )
        
        putaway_hours_over = [
            r.putaway_sla_hours_over for r in records
            if r.putaway_sla_hours_over is not None
        ]
        avg_putaway_hours_over = (
            sum(putaway_hours_over) / len(putaway_hours_over)
            if putaway_hours_over else None
        )
        
        # Count by miss reason categories
        rdc_workload_count = sum(
            1 for r in records 
            if r.miss_reason == "RDC WORKLOAD NOT COMPLETE"
        )
        
        # For RDC Workload, the "hours missed" is the receiving to putaway time
        # if putaway exists, otherwise it's ongoing
        rdc_workload_times = [
            r.receiving_to_putaway_hours for r in records
            if r.miss_reason == "RDC WORKLOAD NOT COMPLETE" 
            and r.receiving_to_putaway_hours is not None
        ]
        avg_rdc_workload_hours = (
            sum(rdc_workload_times) / len(rdc_workload_times)
            if rdc_workload_times else None
        )
        
        dc_ops_count = sum(
            1 for r in records
            if r.miss_reason == "DC OPS"
        )
        
        receipt_timing_count = sum(
            1 for r in records
            if r.miss_reason == "RECEIPT TIMING"
        )

        # --- TUP summary (three accountability scenarios) ---
        tup_flagged_within_sla = sum(
            1 for r in records if r.tup_declared_within_sla is True
        )
        tup_flagged_after_sla = sum(
            1 for r in records if r.tup_declared_within_sla is False
        )
        tup_not_flagged = sum(
            1 for r in records if r.tup_declared_within_sla is None
        )

        gate_to_tup_vals = [
            r.gate_to_tup_hours for r in records
            if r.gate_to_tup_hours is not None
        ]
        avg_gate_to_tup = (
            sum(gate_to_tup_vals) / len(gate_to_tup_vals)
            if gate_to_tup_vals else None
        )

        tup_to_received_vals = [
            r.tup_to_received_hours for r in records
            if r.tup_to_received_hours is not None
        ]
        avg_tup_to_received = (
            sum(tup_to_received_vals) / len(tup_to_received_vals)
            if tup_to_received_vals else None
        )
        
        return SLASummary(
            total_records=total_records,
            total_misses=total_misses,
            total_obsl_miss_units=total_obsl_miss_units,
            unload_sla_drop_count=unload_sla_drop_count,
            unload_sla_assembly_count=unload_sla_assembly_count,
            unload_sla_staple_count=unload_sla_staple_count,
            unload_sla_live_count=unload_sla_live_count,
            unload_sla_live_assembly_count=unload_sla_live_assembly_count,
            unload_sla_live_staple_count=unload_sla_live_staple_count,
            avg_gate_to_receiving_hours=avg_gate_to_receiving,
            avg_assembly_tup_to_received=avg_assembly_tup_to_received,
            avg_staple_gate_to_receiving=avg_staple_gate_to_receiving,
            avg_assembly_unload_hours_over=avg_assembly_unload_hours_over,
            avg_staple_unload_hours_over=avg_staple_unload_hours_over,
            putaway_sla_miss_count=putaway_sla_miss_count,
            avg_putaway_sla_hours_over=avg_putaway_hours_over,
            avg_receiving_to_putaway_hours=avg_receiving_to_putaway,
            rdc_workload_count=rdc_workload_count,
            avg_rdc_workload_hours_missed=avg_rdc_workload_hours,
            dc_ops_count=dc_ops_count,
            receipt_timing_count=receipt_timing_count,
            tup_flagged_within_sla=tup_flagged_within_sla,
            tup_flagged_after_sla=tup_flagged_after_sla,
            tup_not_flagged=tup_not_flagged,
            avg_gate_to_tup_hours=avg_gate_to_tup,
            avg_tup_to_received_hours=avg_tup_to_received,
        )
    
    def get_miss_reason_breakdown(
        self,
        records: List[FillRateRecord]
    ) -> List[MissReasonBreakdown]:
        """Get breakdown of misses by reason.
        
        Args:
            records: List of fill rate records
        
        Returns:
            List of MissReasonBreakdown objects
        """
        if not records:
            return []
        
        # Count by miss reason
        reason_counts = {}
        for record in records:
            reason = record.miss_reason or "Unknown"
            reason_counts[reason] = reason_counts.get(reason, 0) + 1
        
        total = len(records)
        
        return [
            MissReasonBreakdown(
                reason=reason,
                count=count,
                percentage=round((count / total) * 100, 2)
            )
            for reason, count in sorted(
                reason_counts.items(),
                key=lambda x: x[1],
                reverse=True
            )
        ]
