# Missing GDP Fields Analysis

## 📊 Summary

Your GDP CSV export has **additional fields** that we can't find in BigQuery tables. This means GDP is likely using:
1. A different data source (API, different BigQuery project)
2. A stored procedure that constructs JSON dynamically
3. WMS event tables we don't have access to

---

## ✅ What We HAVE (Working in Dashboard)

### From BigQuery tables:
| Field | Source | Status |
|-------|--------|--------|
| **Review Date** | RCA table | ✅ Working |
| **Item Number, Description** | RCA table | ✅ Working |
| **DC Number, Store** | RCA table | ✅ Working |
| **Miss Group/Reason/Sub** | RCA table | ✅ Working |
| **OBSL Miss Units** | RCA table | ✅ Working |
| **Receiving Timestamp** | PO intermediate table | ✅ Working |
| **Del Gate In Timestamp** | PO intermediate table | ✅ Working |
| **Putaway Timestamp** | PO intermediate table | ✅ Working |
| **GATE→RCV Hours** | **Calculated** | ✅ **NEW!** |
| **RCV→PUT Hours** | **Calculated** | ✅ **NEW!** |
| **GLS Pallet Tag** | PO intermediate (rcv_unit_tag_id) | ✅ **NEW!** |
| **SLA Flags** | PO intermediate | ✅ **NEW!** |
| **OTIF Indicators** | PO intermediate | ✅ **NEW!** |

---

## ❌ What We're MISSING (In GDP but not in BQ)

### Fields in your GDP CSV that don't exist in BigQuery:

| Field | GDP CSV Value Example | Why Missing |
|-------|----------------------|-------------|
| **Shipment JSON** | `[{"SHIP_UNIT_NBR":"30240","FUNCTION_ID":"101",...}]` | Not in OBSL tables |
| **Receiving JSON** | `[{"po_line_nbr":"5","receiver_nbr":"682591",...}]` | Not in OBSL tables |
| **Tup Snapshot Ts** | `2026-05-08 03:00:00` | Not in OBSL tables |
| **TUP DECLARED** | Calculated from Tup Snapshot | Can't calculate without timestamp |
| **GATE→TUP H** | Calculated | Can't calculate without TUP snapshot |
| **TUP→RCV H** | Calculated | Can't calculate without TUP snapshot |

---

## 🔍 What the JSON Fields Contain

### Shipment JSON Structure:
```json
[
  {
    "SHIP_UNIT_NBR": "30240",        ← GLS Pallet number (978/979)
    "FUNCTION_ID": "101",             ← Event type (101=receive, 246=ship)
    "PICK_TYPE_CODE": "DQRB",
    "DIV_NBR": 45,
    "EVENT_TIMESTAMP": "2026-05-10T07:20:09.435",
    "LABEL_TIMESTAMP": "2026-05-10T07:20:09"
  }
]
```

**This contains:**
- ✅ **GLS Pallet History** - All ship unit events
- ✅ **Event timestamps** - When each event occurred
- ✅ **Function codes** - Receive (101), Ship (246), Putaway, etc.

### Receiving JSON Structure:
```json
[
  {
    "po_line_nbr": "5",
    "receiver_nbr": "682591",
    "receiving_timestamp": "2026-05-07T00:53:03",
    "extract_id": "6070-009787627440"
  }
]
```

**This contains:**
- ✅ **Receiver number** - WMS receiving document
- ✅ **Receiving timestamp** - Exact receive time
- ✅ **Extract ID** - WMS system ID

---

## 💡 Why This Matters

**You specifically want:**
1. ✅ **GLS Pallet History (978/979 numbers)** → This is in Shipment JSON
2. ❌ **TUP analysis** → Requires Tup Snapshot Ts
3. ✅ **Gate→RCV hours** → We can calculate this! ✅ Already done!
4. ❌ **TUP→RCV hours** → Requires TUP snapshot

---

## 🎯 Questions to Ask Your GDP Team

**To get full parity with GDP export, ask:**

### Question 1: Shipment JSON
> "Where does the **Shipment JSON** field come from in the 'RDC Detailed List' export?  
> Is it from a BigQuery table, stored procedure, or external API?"

### Question 2: Receiving JSON  
> "Where does the **Receiving JSON** field come from?  
> What BigQuery table or WMS data source contains this?"

### Question 3: TUP Snapshot
> "Where does the **Tup Snapshot Ts** (TUP snapshot timestamp) field come from?  
> Is there a `tup_data` table or view we should use?"

### Question 4: Data Source
> "Does GDP use BigQuery tables from `wmt-supply-chain-obsl` project, or is there a different project/dataset we should access?"

### Question 5: Export Method
> "How does GDP generate the 'RDC Detailed List.csv' export?  
> Is there a stored procedure, view, or API endpoint we can use?"

---

## 🔧 Possible Solutions

### Option A: GDP Team Provides Table Names
**If they tell us the tables:**
- Add them to our BigQuery query
- Parse the JSON to extract ship unit history
- Display GLS pallet events in dashboard

### Option B: Use What We Have
**Current capabilities:**
- ✅ All miss reason data
- ✅ OBSL quantities
- ✅ Gate→RCV hours (calculated)
- ✅ RCV→PUT hours (calculated)
- ✅ Basic GLS pallet tag (single ID, not full history)
- ❌ No event-level pallet tracking
- ❌ No TUP analysis

### Option C: Reconstruct from WMS Tables
**If we can find WMS event tables:**
- Look for shipment tracking tables
- Join by ship unit number / delivery ID
- Build our own JSON from events

---

## 📋 What We Have Right Now

**Your dashboard currently provides:**

### ✅ **Core Analytics (Working)**
- Fill rate miss analysis
- OBSL miss units tracking
- Miss reason breakdown
- Store-level exceptions
- Time-based filtering

### ✅ **NEW Features (Just Added)**
- **Gate→RCV hours** - Calculated from timestamps
- **RCV→PUT hours** - Calculated from timestamps  
- **GLS Pallet Tag** - Single tag ID (from `rcv_unit_tag_id`)
- **SLA Flags** - Unload SLA, Putaway SLA indicators
- **OTIF Flags** - On-time, In-full indicators

### ❌ **Missing (Need More Data)**
- GLS Pallet Event History (full 978/979 event timeline)
- TUP analysis (within 48h, after 48h, no TUP)
- TUP-related hour calculations
- Shipment event details
- Receiving event details

---

## 🚀 Recommended Next Steps

### 1. **Contact GDP Team (High Priority)**
Send them the questions above to find:
- Shipment JSON source
- Receiving JSON source
- TUP Snapshot Ts source

### 2. **Use Current Dashboard (Available Now)**
- Gate→RCV and RCV→PUT hours work great!
- GLS pallet tag (single ID) is available
- All miss reason analysis working
- Full OBSL tracking working

### 3. **Once We Get Table Names**
- I can add JSON parsing in 10 minutes
- Extract ship unit event history
- Build GLS pallet timeline view
- Add TUP calculations

---

## 📞 Contact Info Needed

**Ask your GDP contact:**
- Name/email of person who manages the BigQuery exports
- Slack channel for GDP technical support
- Documentation for their BigQuery schema
- Access to their stored procedures (if any)

---

## 🎁 Bottom Line

**You have a WORKING dashboard with:**
- ✅ 51,435 records from BigQuery
- ✅ All miss reason data
- ✅ Calculated hour metrics (NEW!)
- ✅ Basic GLS pallet tags (NEW!)
- ✅ SLA tracking (NEW!)

**To get full GDP parity, we need:**
- ❌ Shipment JSON (for pallet event history)
- ❌ Receiving JSON (for detailed receiving data)
- ❌ TUP Snapshot Ts (for TUP analysis)

**These exist in GDP exports but not in the BigQuery tables we've checked.**  
**Ask the GDP team where they get these fields!**

---

**Once you get those table names, I'll integrate them immediately!** 🐶
