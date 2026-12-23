# Archive

Historical notes from the early BigQuery investigation. Kept for context only.

- `BIGQUERY_DATA_GAP.md`, `MISSING_GDP_FIELDS.md`, `STATUS_UPDATE.md` describe a gap
  (no 2026 timestamps, JSON, or TUP data) that is **resolved**. `fetch_gdp_bq.py` now queries
  `us_supplychain_obsl_tables.obsl-rca-all-channels-hist`, which has receiving/gate/putaway
  timestamps, `TUP_SNAPSHOT_TS`, `shipment_json`, and `receiving_json`.
