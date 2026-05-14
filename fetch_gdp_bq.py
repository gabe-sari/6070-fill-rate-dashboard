"""Fetch fill-rate data from BigQuery OBSL tables.

This module replaces fetch_gdp.py for BigQuery-based deployments.
Uses service account authentication (no expiring SSOTOKEN needed).

Data sources:
  - obsl_po_data: Inbound timestamps (receiving, gate-in, putaway)
  - obsl_rca_data: Miss reasons, item details, DC info

Requires:
  - AD group: gcp-sc-obsl-read
  - Service account JSON key
  - GOOGLE_APPLICATION_CREDENTIALS env var
"""
import argparse
import json
import sys
import os
from pathlib import Path
from datetime import datetime, timedelta
from typing import Optional

import pandas as pd
from dotenv import load_dotenv

# Load environment before importing BQ client
load_dotenv()

try:
    from google.cloud import bigquery
    from google.oauth2 import service_account
    BQ_AVAILABLE = True
except ImportError:
    BQ_AVAILABLE = False
    print("ERROR: google-cloud-bigquery not installed.")
    print("Install with: uv pip install google-cloud-bigquery")
    sys.exit(1)


# Table names
BQ_PROJECT = os.getenv("BQ_PROJECT", "wmt-supply-chain-obsl")
BQ_BILLING_PROJECT = os.getenv("BQ_BILLING_PROJECT", BQ_PROJECT)  # Fall back to data project if not set

# Use intermediate_time_level table - has 2026 timestamp data!
PO_TABLE = f"{BQ_PROJECT}.us_supplychain_obsl_it_tables.obsl_po_data_intermediate_time_level"
RCA_TABLE = f"{BQ_PROJECT}.us_supplychain_obsl_tables.obsl_rca_data"


def get_bigquery_client() -> bigquery.Client:
    """Initialize BigQuery client with service account or user credentials."""
    from google.auth import default
    import google.auth.exceptions
    
    creds_path = os.getenv("GOOGLE_APPLICATION_CREDENTIALS")
    billing_project = os.getenv("BQ_BILLING_PROJECT", BQ_PROJECT)
    
    # Check if we should use service account or application default credentials
    if creds_path and Path(creds_path).exists():
        # Try to detect if it's a service account or user credentials file
        try:
            import json
            with open(creds_path, 'r') as f:
                creds_data = json.load(f)
            
            # If it has 'client_email', it's a service account
            if 'client_email' in creds_data:
                # Service account authentication
                credentials = service_account.Credentials.from_service_account_file(
                    creds_path,
                    scopes=["https://www.googleapis.com/auth/bigquery.readonly"]
                )
                print(f"[INFO] Using service account: {credentials.service_account_email}")
            else:
                # Application default credentials (user account)
                credentials, _ = default(quota_project_id=billing_project)
                print(f"[INFO] Using application default credentials (user account)")
        except Exception as e:
            # Fall back to application default credentials
            print(f"[WARN] Could not parse credentials file, using application default: {e}")
            credentials, _ = default(quota_project_id=billing_project)
    else:
        # No credentials file, use application default (gcloud auth)
        print(f"[INFO] No credentials file, using application default (gcloud auth)")
        credentials, _ = default(quota_project_id=billing_project)
    
    return bigquery.Client(
        credentials=credentials,
        project=billing_project  # This is where jobs/queries run
    )


def build_query(
    start_date: str,
    end_date: str,
    dc_number: int,
    miss_reason: Optional[str] = None,
    miss_sub_reason: Optional[str] = None,
) -> str:
    """Build SQL query to join OBSL PO data with RCA data.
    
    Args:
        start_date: YYYY-MM-DD
        end_date: YYYY-MM-DD
        dc_number: DC nu.g., 6070)
        miss_reason: Optional filter (e.g., "RECEIPT TIMING")
        miss_sub_reason: Optional filter (e.g., "PUTAWAY SLA")
    
    Returns:
        SQL query string
    """
    # Build WHERE conditions
    where_conditions = [
        f"rca.WHSE_NBR = {dc_number}",
        f"rca.REVIEW_DATE BETWEEN '{start_date}' AND '{end_date}'",
        # Note: PO data might be NULL (LEFT JOIN), that's OK
    ]
    
    if miss_reason:
        where_conditions.append(f"rca.MISS_REASON = '{miss_reason}'")
    
    if miss_sub_reason:
        where_conditions.append(f"rca.MISS_SUB_REASON = '{miss_sub_reason}'")
    
    where_clause = " AND ".join(where_conditions)
    
    # Map BQ columns to GDP API column names (for compatibility with DataProcessor)
    query = f"""
    SELECT 
      -- Identifiers
      rca.REVIEW_DATE as `Review Date`,
      rca.WM_WEEK as `Walmart Week`,
      CAST(rca.ITEM_NBR AS STRING) as `Item Number`,
      rca.ITEM_DESC as `Item Description`,
      CAST(rca.WHSE_NBR AS STRING) as `DC Number`,
      po.DC_NBR as dc_number_int,
      
      -- Order/Delivery Info
      rca.OMS_PO_NBR as `OMS PO Number`,
      po.XREF_PO_NBR as `XREF PO Number`,
      CAST(po.DELIVERY_TYPE_CODE AS STRING) as `Delivery Type Code`,
      
      -- Miss Categorization
      rca.MISS_GROUP as `Miss Group`,
      rca.MISS_REASON as `Miss Reason`,
      rca.MISS_SUB_REASON as `Miss Sub Reason`,
      
      -- Timestamps (handle multiple formats in intermediate_time_level table)
      COALESCE(
        SAFE.PARSE_TIMESTAMP('%Y-%m-%dT%H:%M:%S', po.receiving_timestamp),
        SAFE.PARSE_TIMESTAMP('%Y-%m-%d %H:%M:%S', po.receiving_timestamp),
        SAFE.PARSE_TIMESTAMP('%Y-%m-%dT%H:%M', po.receiving_timestamp)
      ) as receiving_timestamp_parsed,
      COALESCE(
        SAFE.PARSE_TIMESTAMP('%Y-%m-%dT%H:%M:%S', po.del_gate_in_timestamp),
        SAFE.PARSE_TIMESTAMP('%Y-%m-%d %H:%M:%S', po.del_gate_in_timestamp),
        SAFE.PARSE_TIMESTAMP('%Y-%m-%dT%H:%M', po.del_gate_in_timestamp)
      ) as del_gate_in_timestamp_parsed,
      COALESCE(
        SAFE.PARSE_TIMESTAMP('%Y-%m-%dT%H:%M:%S', po.putaway_ts),
        SAFE.PARSE_TIMESTAMP('%Y-%m-%d %H:%M:%S', po.putaway_ts),
        SAFE.PARSE_TIMESTAMP('%Y-%m-%dT%H:%M', po.putaway_ts)
      ) as putaway_timestamp_parsed,
      
      po.receiving_timestamp as `Receiving Timestamp`,
      po.del_gate_in_timestamp as `Del Gate In Timestamp`,
      po.putaway_ts as `Putaway Timestamp`,
      
      -- Calculated Hours (GDP-style metrics)
      TIMESTAMP_DIFF(
        COALESCE(
          SAFE.PARSE_TIMESTAMP('%Y-%m-%dT%H:%M:%S', po.receiving_timestamp),
          SAFE.PARSE_TIMESTAMP('%Y-%m-%d %H:%M:%S', po.receiving_timestamp),
          SAFE.PARSE_TIMESTAMP('%Y-%m-%dT%H:%M', po.receiving_timestamp)
        ),
        COALESCE(
          SAFE.PARSE_TIMESTAMP('%Y-%m-%dT%H:%M:%S', po.del_gate_in_timestamp),
          SAFE.PARSE_TIMESTAMP('%Y-%m-%d %H:%M:%S', po.del_gate_in_timestamp),
          SAFE.PARSE_TIMESTAMP('%Y-%m-%dT%H:%M', po.del_gate_in_timestamp)
        ),
        HOUR
      ) as gate_to_rcv_hours,
      
      TIMESTAMP_DIFF(
        COALESCE(
          SAFE.PARSE_TIMESTAMP('%Y-%m-%dT%H:%M:%S', po.putaway_ts),
          SAFE.PARSE_TIMESTAMP('%Y-%m-%d %H:%M:%S', po.putaway_ts),
          SAFE.PARSE_TIMESTAMP('%Y-%m-%dT%H:%M', po.putaway_ts)
        ),
        COALESCE(
          SAFE.PARSE_TIMESTAMP('%Y-%m-%dT%H:%M:%S', po.receiving_timestamp),
          SAFE.PARSE_TIMESTAMP('%Y-%m-%d %H:%M:%S', po.receiving_timestamp),
          SAFE.PARSE_TIMESTAMP('%Y-%m-%dT%H:%M', po.receiving_timestamp)
        ),
        HOUR
      ) as rcv_to_put_hours,
      
      -- SLA Flags and Indicators
      po.UNLOAD_SLA_IND_TEMP as unload_sla_ind,
      po.PUTAWAY_IND_TEMP as putaway_sla_ind,
      po.ON_TIME_IND_IT as on_time_ind,
      po.IN_FULL_IND_IT as in_full_ind,
      
      -- GLS Pallet Tag (978/979 numbers)
      po.rcv_unit_tag_id as gls_pallet_tag,
      
      -- Quantities
      rca.TTL_NEED as `TTL Need`,
      rca.SYS_NEED as `SYS Need`,
      rca.STR_NEED as `STR Need`,
      rca.BYR_NEED as `BYR Need`,
      rca.TTL_OUT as `TTL Out`,
      rca.TTL_SHIP as `TTL Ship`,
      rca.TTL_MISSED_CASES as `OBSL Miss`,
      rca.CAPPED as `Capped`,
      po.receiving_qty as receiving_qty,
      po.putaway_qty as putaway_qty,
      
      -- Metadata
      rca.CHANNEL as `Channel`,
      rca.DC_NETWORK as `DC Network`,
      rca.DC_REGION as `DC Region`,
      rca.MABD_DATE as `MABD Date`,
      po.must_arrive_dt as must_arrive_date,
      
      -- Additional fields
      rca.VENDOR as vendor_name,
      rca.DEPT_DESC as department
      -- Note: UNLOAD_SLA_IND and PUTAWAY_IND not in intermediate_time_level table
      
    FROM 
      `{RCA_TABLE}` rca
    INNER JOIN 
      `{PO_TABLE}` po
    ON 
      po.DC_NBR = rca.WHSE_NBR
      AND CAST(po.OMS_PO_NBR AS STRING) = rca.OMS_PO_NBR
      AND po.prime_xref_item_nbr = rca.ITEM_NBR
    WHERE 
      {where_clause}
    ORDER BY 
      rca.REVIEW_DATE DESC,
      po.receiving_timestamp DESC
    """
    
    return query


def fetch_from_bigquery(
    start_date: str,
    end_date: str,
    dc_number: int,
    miss_reason: Optional[str] = None,
    miss_sub_reason: Optional[str] = None,
) -> pd.DataFrame:
    """Fetch fill rate data from BigQuery.
    
    Returns:
        DataFrame with columns matching GDP API format
    """
    print(f"\nBigQuery fetch: DC {dc_number}  |  {start_date} -> {end_date}")
    if miss_reason:
        print(f"  Filter: miss_reason = {miss_reason}")
    if miss_sub_reason:
        print(f"  Filter: miss_sub_reason = {miss_sub_reason}")
    print("=" * 70)
    
    client = get_bigquery_client()
    query = build_query(start_date, end_date, dc_number, miss_reason, miss_sub_reason)
    
    print("\nExecuting query...")
    print(f"Tables: {PO_TABLE}")
    print(f"        {RCA_TABLE}")
    
    try:
        df = client.query(query).to_dataframe()
        print(f"\n[SUCCESS] Query complete: {len(df):,} rows returned")
        
        if len(df) == 0:
            print("\n[WARNING] No records found. This could mean:")
            print("    - No data for this date range/DC")
            print("    - Filters are too restrictive")
            print("    - Data hasn't been loaded yet for recent dates")
        
        return df
    
    except Exception as e:
        print(f"\n[ERROR] BigQuery error: {e}")
        raise


def fetch_all_pages(
    token: str,  # Ignored for BQ, kept for API compatibility
    start_date: str,
    end_date: str,
    dc_number: int,
    miss_sub_reason: Optional[str] = None,
    miss_reason: Optional[str] = None,
) -> list[dict]:
    """Fetch data from BigQuery (API-compatible wrapper).
    
    This function signature matches fetch_gdp.py for drop-in replacement.
    The token parameter is ignored (BQ uses service account).
    
    Returns:
        List of record dictionaries (compatible with rows_to_dataframe)
    """
    df = fetch_from_bigquery(
        start_date,
        end_date,
        dc_number,
        miss_reason=miss_reason,
        miss_sub_reason=miss_sub_reason,
    )
    
    # Convert DataFrame to list of dicts (matching GDP API format)
    return df.to_dict('records')


def rows_to_dataframe(rows: list[dict]) -> pd.DataFrame:
    """Convert BQ rows to DataFrame (API-compatible wrapper)."""
    return pd.DataFrame(rows)


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Fetch fill rate data from BigQuery OBSL tables"
    )
    parser.add_argument("--dc", default="6070", help="DC Number")
    parser.add_argument("--start", required=True, help="Start date YYYY-MM-DD")
    parser.add_argument("--end", required=True, help="End date YYYY-MM-DD")
    parser.add_argument("--miss-reason", default=None, help="Filter by miss reason")
    parser.add_argument("--miss-sub-reason", default=None, help="Filter by miss sub reason")
    parser.add_argument("--output", default="bq_results.json", help="Output file")
    args = parser.parse_args()
    
    dc_number = int(args.dc)
    
    # Fetch data
    df = fetch_from_bigquery(
        args.start,
        args.end,
        dc_number,
        miss_reason=args.miss_reason,
        miss_sub_reason=args.miss_sub_reason,
    )
    
    if len(df) == 0:
        print("\n[ERROR] No data returned. Exiting.")
        sys.exit(1)
    
    # Process with DataProcessor
    try:
        from services.data_processor import DataProcessor
        processor = DataProcessor()
        records = processor.process_records(df)
        dashboard = processor.create_dashboard_response(records)
        
        result = dashboard.model_dump()
        result["data_source"] = "bigquery"
        
        # Save results
        output_path = Path(args.output)
        output_path.write_text(json.dumps(result, indent=2))
        
        # Print summary
        s = dashboard.summary
        print("\n" + "=" * 70)
        print("SUMMARY")
        print("=" * 70)
        print(f"  Total Exception Records : {s.total_misses:,}")
        print(f"  OBSL Miss Units         : {s.total_obsl_miss_units:,}")
        print(f"  Putaway SLA miss count  : {s.putaway_sla_miss_count:,}")
        print(f"  Unload SLA Drop         : {s.unload_sla_drop_count:,}")
        print(f"  Unload SLA Live         : {s.unload_sla_live_count:,}")
        print(f"  RDC Workload            : {s.rdc_workload_count:,}")
        print(f"  Avg Gate->Receiving hrs : {s.avg_gate_to_receiving_hours}")
        print(f"  Avg Putaway over SLA    : {s.avg_putaway_sla_hours_over}")
        print(f"\n  Saved to: {output_path}")
        print("=" * 70)
    
    except ImportError:
        print("\n[WARNING] DataProcessor not available. Saving raw data only.")
        output_path = Path(args.output.replace('.json', '_raw.csv'))
        df.to_csv(output_path, index=False)
        print(f"\n  Saved {len(df):,} rows to: {output_path}")


if __name__ == "__main__":
    main()
