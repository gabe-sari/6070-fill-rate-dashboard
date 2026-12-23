# BigQuery vs GDP Data Gap Analysis

## Summary

The BigQuery dashboard is returning RCA data successfully (35K+ records) but is missing timestamp-based analytics because the **PO table only has 2024 data** while the **RCA table has 2026 data**.

---

## What's Working ✅

From BigQuery RCA table (current 2026 data):
- ✅ Review Date, Walmart Week
- ✅ Item Number, Item Description  
- ✅ DC Number, Store Number
- ✅ Miss Group, Miss Reason, Miss Sub Reason
- ✅ TTL Need, SYS Need, STR Need, BYR Need
- ✅ TTL Out, TTL Ship, OBSL Miss, Capped
- ✅ Channel, DC Network, DC Region
- ✅ MABD Date
- ✅ Vendor, Department
- ✅ OMS PO Number, Load ID

---

## What's Missing ❌

From PO table (only has 2024 data, not 2026):
- ❌ Receiving Timestamp
- ❌ Del Gate In Timestamp
- ❌ Putaway Timestamp
- ❌ Tup Snapshot Ts
- ❌ Delivery Type Code
- ❌ XREF PO Number
- ❌ Unload SLA Indicator
- ❌ Putaway SLA Indicator

**Impact:**
- ❌ TUP analysis (all zeros)
- ❌ Putaway SLA hours breakdown (all zeros)
- ❌ Unload SLA Drop hours breakdown (all zeros)
- ❌ Gate-to-Receiving hours calculation
- ❌ Putaway hours over SLA calculation

---

## GDP CSV vs BigQuery Comparison

### GDP CSV has (from your file):
```
Review Date: 2026-05-08
Walmart Week: 202614
Item Number: 679672065
OBSL Miss: 1.0
Miss Reason: RECEIPT TIMING
Miss Sub Reason: UNLOAD SLA DROP
Receiving Timestamp: 2026-05-10 07:20:09  ← HAS 2026 DATA!
Del Gate In Timestamp: 2026-05-07 16:49:18  ← HAS 2026 DATA!
Tup Snapshot Ts: 2026-05-08 03:00:00  ← HAS 2026 DATA!
Delivery Type Code: DROP
OMS PO Number: 997286279
XREF PO Number: 8232564698
```

### BigQuery has:
```
Review Date: 2026-05-08  ✅ from RCA
Walmart Week: 202614  ✅ from RCA
Item Number: 679672065  ✅ from RCA
OBSL Miss: 1.0  ✅ from RCA
Miss Reason: RECEIPT TIMING  ✅ from RCA
Miss Sub Reason: UNLOAD SLA DROP  ✅ from RCA
Receiving Timestamp: NULL  ❌ PO table only has 2024
Del Gate In Timestamp: NULL  ❌ PO table only has 2024
Tup Snapshot Ts: NULL  ❌ PO table only has 2024
Delivery Type Code: NULL  ❌ PO table only has 2024
OMS PO Number: 997286279  ✅ from RCA
XREF PO Number: NULL  ❌ PO table only has 2024
```

---

## Questions for Investigation

### 1. **Where does GDP get the 2026 timestamps?**

Options:
- **Different BigQuery table?** (not in `obsl_po_data`)
- **Different dataset/view?** (we only checked one table)
- **Real-time API?** (GDP enriches RCA data with live data)
- **Materialized view?** (pre-joined table with all fields)

### 2. **Are there other OBSL tables we should check?**

Known tables:
- `wmt-supply-chain-obsl.us_supplychain_obsl_tables.obsl_rca_data` ✅ Has 2026
- `wmt-supply-chain-obsl.us_supplychain_obsl_it_tables.obsl_po_data` ❌ Only 2024

Possible tables to investigate:
- `obsl_delivery_data`?
- `obsl_timestamp_data`?
- `obsl_consolidated`?
- Other datasets in `wmt-supply-chain-obsl` project?

### 3. **Is there a view/procedure that GDP uses?**

GDP might be calling:
- A stored procedure
- A view that joins multiple tables
- A different schema/version of the data

---

## Immediate Solutions

### Option A: RCA-Only Mode (Current)

**What we have NOW:**
- Show miss reason analysis
- Show OBSL miss units  
- Show all RCA-based metrics
- Document that timestamps are unavailable

**Pros:**
- ✅ Works immediately
- ✅ Core analytics available
- ✅ 35K+ records per day

**Cons:**
- ❌ No TUP analysis
- ❌ No SLA hour breakdowns
- ❌ Dashboard looks incomplete

### Option B: Find the Right Table

**Actions needed:**
1. Ask Supply Chain team: "Where does GDP get timestamp data for 2026?"
2. Check for other OBSL tables in BigQuery
3. Look for views/procedures GDP might use
4. Check if PO table has partitions/versions with 2026 data

### Option C: Hybrid Approach

**Use RCA for 2026, PO for historical:**
- 2026 data: RCA only (no timestamps)
- 2024 data: RCA + PO join (full features)
- Document the limitation in UI

---

## Recommended Next Steps

1. **Ask your team/contact:**
   - "Which BigQuery table has `Receiving Timestamp` and `Del Gate In Timestamp` for current/2026 data?"
   - "Does GDP use a different table or view than `obsl_po_data`?"
   - "Is there a consolidated/materialized view that has everything?"

2. **Search BigQuery:**
   - List all tables in `wmt-supply-chain-obsl` project
   - Look for tables with names like: delivery, timestamp, shipment, consolidated
   - Check for views that join RCA + PO + others

3. **Temporary workaround:**
   - Accept that timestamp features won't work for 2026 data
   - Focus on miss reason analysis (which works great!)
   - Document known limitations in dashboard

---

## Code Changes Needed

### If we find the right table:

Update `fetch_gdp_bq.py`:
```python
# Join with correct timestamp table
FROM rca_table 
LEFT JOIN [NEW_TIMESTAMP_TABLE]
  ON [correct_join_keys]
```

### If we don't find it:

Update dashboard UI to show:
```
⚠️ Timestamp-based analytics unavailable for current data
✅ Miss reason analysis fully functional
✅ OBSL quantities accurate
ℹ️  Contact Supply Chain team for timestamp data access
```

---

## Current Status

**Dashboard:**
- ✅ Running on port 8002
- ✅ BigQuery mode active
- ✅ RCA data loading successfully
- ⚠️  Timestamp features not working (PO data mismatch)

**Data Coverage:**
- ✅ RCA table: 2021-2026 (full coverage)
- ⚠️  PO table: 2024 only (limited)
- ❌ Timestamp gap: Need 2026 PO/delivery data

---

**ACTION REQUIRED:** 

**Gabe, can you ask your Supply Chain contact:**
1. Where does GDP get the timestamp data for 2026?
2. Is there a different BigQuery table we should use?
3. What's the correct way to query for delivery/receiving timestamps?

Once we know the right table, I can update the query in 5 minutes! 🐶
