# RDC Fill Rate Dashboard + Associate Hours Tool — Fusion Analysis

**Date:** 2026-04-28  
**Compared:**
- `Associate_Hours_Validation_Tool.html` (standalone labor hours tracker)
- `rdc-fillrate-dashboard/` (FastAPI + HTMX fill rate dashboard)

---

## 🎯 Executive Summary

Both tools share **>90% architectural DNA**:
- ✅ Same Walmart color scheme (exact CSS vars)
- ✅ Same UI patterns (summary cards, expandable rows, search, export)
- ✅ Same workflow (upload → parse → group → calculate → visualize)
- ✅ Same target user (DC 6070 operations)

**Key difference:**
| Aspect | Associate Hours Tool | Fill Rate Dashboard |
|--------|---------------------|---------------------|
| **Backend** | None (standalone HTML) | FastAPI (Python) |
| **Data source** | CSV/Excel upload | GDP/AIS/GLS APIs + upload |
| **Parsing** | SheetJS (client-side) | pandas (server-side) |
| **State** | In-memory JS (resets on refresh) | Server-side + optional DB |
| **Deployment** | File share / email / Confluence | Web server (http://localhost:8001) |

**Fusion recommendation:** **Embed Associate Hours tool as a tab in the main dashboard** (Option A below).

---

## 📊 Feature Comparison

| Feature | Hours Tool | Fill Rate Dashboard | Fusion Target |
|---------|-----------|---------------------|---------------|
| **Multi-file upload** | ✅ Drag & drop, merge multiple CSVs | ✅ CSV upload | ✅ Unified uploader |
| **Data grouping** | By Associate Number | By Load ID / PO | ✅ Both |
| **Summary cards** | Total / Over / Under / Exact | Total / On-time / Late / Missed | ✅ Side-by-side |
| **Expandable rows** | Show department breakdown | Show shipment details | ✅ Same pattern |
| **Search/filter** | Name, number, shift | DC, GHD type, date range | ✅ Unified filters |
| **Export Excel** | ✅ SheetJS (client-side) | ❌ (planned) | ✅ Add to both |
| **Status highlighting** | Red (over) / Green (under) / Yellow (exact) | Red (late) / Green (on-time) | ✅ Shared color logic |
| **Real-time calc** | ✅ Client-side | ✅ Server-side | ✅ Keep both (performance) |
| **Multi-file merge** | ✅ Pill UI with remove buttons | ❌ Single file only | ✅ Port pill UI to dashboard |
| **Shift filter** | ✅ Dropdown (1-6) | ❌ N/A | ✅ Hours tab only |
| **Date range** | Implicitly via "Number of Days" | ✅ Explicit start/end pickers | ✅ Both approaches |

---

## 🏗️ Architecture Overlap

### Shared Patterns

#### 1. **Color System** (100% identical)
```css
:root {
  --blue-100: #0053e2;   /* primary */
  --spark-100: #ffc220;  /* accent */
  --red-100: #ea1100;    /* error/over */
  --green-100: #2a8703;  /* success/under */
  --gray-160: #1a1a1a;   /* text */
}
```

#### 2. **Status Badge Logic**
```js
// Hours Tool
function statusClass(totalHrs, sched) {
  if (totalHrs > sched)  return 'badge-over';   // red
  if (totalHrs < sched)  return 'badge-under';  // green
  return 'badge-exact';                         // yellow
}

// Fill Rate Dashboard (proposed)
function statusClass(fillRate) {
  if (fillRate < 0.95)   return 'badge-late';   // red
  if (fillRate >= 0.99)  return 'badge-ontime'; // green
  return 'badge-partial';                       // yellow
}
```

#### 3. **Summary Cards** (clickable filters)
```html
<!-- Hours Tool -->
<button data-filter="over" class="badge-over">
  <p class="text-2xl">42</p>
  <p class="text-xs">Over 40h</p>
</button>

<!-- Fill Rate Dashboard (current) -->
<div class="stat-card">
  <div class="stat-value">87.3%</div>
  <div class="stat-label">Fill Rate</div>
</div>
```
**⚠️ Hours tool has clickable cards → fill rate dashboard should too.**

#### 4. **Expandable Detail Rows**
```js
// Hours Tool
tr.addEventListener('click', () => toggleDetail(tr, detailId));

// Fill Rate Dashboard
// Same pattern in _dash_modal.html line 359+
```

#### 5. **Export to Excel**
```js
// Hours Tool uses SheetJS (client-side)
const wb = XLSX.utils.book_new();
XLSX.utils.book_append_sheet(wb, summarySheet, 'Summary');
XLSX.writeFile(wb, `DC6070_AssociateHours_${date}.xlsx`);

// Fill Rate Dashboard → should add this (current export is CSV only)
```

---

## 🔗 Fusion Options

### **Option A: Tabbed Unified Dashboard** ⭐ Recommended

Add a second tab to the fill rate dashboard for labor hours.

**New file structure:**
```
rdc-fillrate-dashboard/
  templates/
    dashboard.html          ← Main entry (tab switcher at top)
    _tab_fillrate.html      ← Current dashboard (refactored into include)
    _tab_labor.html         ← Hours tool (ported from standalone HTML)
  static/
    js/
      labor_hours.js        ← Port from Associate_Hours_Validation_Tool.html
      fillrate.js           ← Extract current inline JS
    css/
      walmart_colors.css    ← Shared color system
  main.py
    /dashboard              ← Serve tabbed UI
    /api/upload-labor-csv   ← New endpoint for hours upload
```

**User flow:**
```
http://localhost:8001/dashboard
  ┌─────────────────────────────────┐
  │ [Fill Rate] [Labor Hours]       │ ← Tabs
  └─────────────────────────────────┘
  
Fill Rate tab:
  - Current functionality (GDP/AIS/GLS data)
  - Summary: Total loads, fill %, late shipments
  - Expandable rows: shipment details
  
Labor Hours tab:
  - Upload CSV/Excel (multi-file)
  - Summary: Total associates, over/under hours
  - Expandable rows: department breakdown
  - Export to Excel
```

**Benefits:**
- ✅ Single URL for all DC 6070 ops tools
- ✅ Shared auth (if you add login later)
- ✅ Cross-analysis potential: "Why did fill rate drop on Tuesday?" → check labor hours
- ✅ Zero code duplication (shared CSS, JS utilities)

**Implementation (2-day sprint):**
1. **Day 1 AM:** Extract common CSS → `walmart_colors.css`
2. **Day 1 PM:** Port hours tool JS → `labor_hours.js`, add `/api/upload-labor-csv`
3. **Day 2 AM:** Build tab switcher UI, wire up HTMX for tab loading
4. **Day 2 PM:** Add cross-tab links (e.g., "View labor data for this date range")

---

### **Option B: Side-by-Side Iframe** (Quick & dirty)

Keep hours tool as standalone HTML, embed in dashboard via iframe.

```html
<!-- dashboard.html -->
<div class="tabs">
  <button data-tab="fillrate">Fill Rate</button>
  <button data-tab="labor">Labor Hours</button>
</div>

<div id="fillrate-panel">
  <!-- current dashboard content -->
</div>

<div id="labor-panel" class="hidden">
  <iframe src="/static/Associate_Hours_Validation_Tool.html"></iframe>
</div>
```

**Pros:** 5-minute implementation  
**Cons:** ⚠️ No data sharing, iframe UX is clunky, mobile-unfriendly

---

### **Option C: Separate Deployments** (Status quo)

Keep both tools independent.

**When this makes sense:**
- Different teams own each tool
- No need for cross-analysis
- Limited dev time

---

## 🎨 UI/UX Fusion Wins

### 1. **Unified Header**
```html
<header style="background:var(--blue-100);">
  <nav class="flex gap-4">
    <a href="/dashboard?tab=fillrate">Fill Rate</a>
    <a href="/dashboard?tab=labor">Labor Hours</a>
    <a href="/dashboard?tab=gls">GLS Moves</a> <!-- future -->
  </nav>
  <h1>DC 6070 Operations Dashboard</h1>
</header>
```

### 2. **Unified Summary Cards**
Make them **clickable filters** (like hours tool):
```html
<!-- Current (static) -->
<div class="stat-card">87.3%</div>

<!-- Upgraded (clickable) -->
<button data-filter="late" class="stat-card badge-late">
  <div class="text-2xl">42</div>
  <div class="text-xs">Late shipments</div>
</button>
```

### 3. **Unified Export**
Add SheetJS to fill rate dashboard:
```html
<script src="https://cdn.sheetjs.com/xlsx-0.20.3/package/dist/xlsx.full.min.js"></script>
<button onclick="exportFillRateToExcel()">Export Excel</button>
```

### 4. **Unified Multi-File Upload**
Port the pill UI from hours tool:
```html
<!-- Before (single file) -->
<input type="file" accept=".csv">

<!-- After (multi-file with pills) -->
<input type="file" accept=".csv" multiple>
<div id="file-pills">
  <span>file1.csv (234 rows) <button>✕</button></span>
  <span>file2.csv (567 rows) <button>✕</button></span>
  <button>Clear all</button>
</div>
```

---

## 🚨 Code Quality Observations

### Hours Tool Strengths
- ✅ **Accessibility:** `aria-label`, `aria-expanded`, `role="button"`, focus rings
- ✅ **Defensive coding:** `toNum()` helper, `escHtml()` XSS protection
- ✅ **Performance:** In-memory grouping is O(n), no DB roundtrips
- ✅ **UX polish:** Drag & drop, multi-file merge, clickable cards, expandable rows

### Hours Tool Weaknesses
- ⚠️ **No persistence:** Refresh = lose all data (acceptable for a validation tool)
- ⚠️ **Hardcoded SC Code mapping:** 100+ line `sccDeptMap` object (should be JSON file)
- ⚠️ **No backend validation:** Client can upload malformed data

### Fill Rate Dashboard Strengths
- ✅ **Backend persistence:** Data survives refresh
- ✅ **API-driven:** Can pull live data from GDP/AIS/GLS
- ✅ **Modular:** Separate fetch/process/render layers

### Fill Rate Dashboard Weaknesses
- ⚠️ **No multi-file upload:** Hours tool does this better
- ⚠️ **No Excel export:** Hours tool has it, dashboard doesn't
- ⚠️ **Static summary cards:** Hours tool's are interactive

---

## 📋 Action Plan (Option A Implementation)

### Sprint 1: Foundation (Week 1)
- [ ] Extract shared CSS → `static/css/walmart_colors.css`
- [ ] Create tab switcher UI in `dashboard.html`
- [ ] Move current dashboard content → `_tab_fillrate.html`
- [ ] Add `/api/upload-labor-csv` endpoint (accepts multi-file)

### Sprint 2: Port Labor Tool (Week 2)
- [ ] Create `_tab_labor.html` (port from standalone HTML)
- [ ] Extract JS → `static/js/labor_hours.js`
- [ ] Wire up file upload → server stores in session or temp DB
- [ ] Add export endpoint `/api/export-labor-excel`

### Sprint 3: Cross-Tab Features (Week 3)
- [ ] Add "View labor data" link in fill rate tab (date range filter)
- [ ] Add "View fill rate" link in labor tab
- [ ] Unified search: name/number works across both tabs
- [ ] Add correlation view: fill rate % vs. labor hours by date

### Sprint 4: Polish (Week 4)
- [ ] Port multi-file pill UI to fill rate tab
- [ ] Make summary cards clickable in fill rate tab
- [ ] Add Excel export to fill rate tab
- [ ] Mobile responsive fixes
- [ ] Accessibility audit (WCAG 2.2 Level AA)

---

## 🎯 Quick Wins (Can Do Today)

### 1. Add Excel Export to Fill Rate Dashboard (30 min)
```html
<!-- Add to dashboard.html <head> -->
<script src="https://cdn.sheetjs.com/xlsx-0.20.3/package/dist/xlsx.full.min.js"></script>

<!-- Add button next to existing CSV export -->
<button onclick="exportToExcel()">Export Excel</button>

<script>
function exportToExcel() {
  const data = [...currentRecords].map(r => ({
    'Load ID': r.load_id,
    'PO': r.po,
    'Fill Rate': r.fill_rate,
    'Status': r.status,
  }));
  const wb = XLSX.utils.book_new();
  const ws = XLSX.utils.json_to_sheet(data);
  XLSX.utils.book_append_sheet(wb, ws, 'Fill Rate');
  XLSX.writeFile(wb, `DC6070_FillRate_${new Date().toISOString().slice(0,10)}.xlsx`);
}
</script>
```

### 2. Make Summary Cards Clickable (15 min)
```html
<!-- Change from <div> to <button> -->
<button data-filter="late" onclick="filterByStatus('late')" class="stat-card">
  <div class="stat-value">42</div>
  <div class="stat-label">Late Shipments</div>
</button>

<script>
function filterByStatus(status) {
  // filter currentRecords and re-render table
}
</script>
```

### 3. Extract SC Code Map to JSON (10 min)
```js
// Save hours tool's sccDeptMap to static/data/sc_dept_mapping.json
// Load via fetch() instead of hardcoding
fetch('/static/data/sc_dept_mapping.json')
  .then(r => r.json())
  .then(map => { sccDeptMap = map; });
```

---

## ❓ Questions for You

Before I start building the fusion:

1. **Which option?** A (tabbed dashboard), B (iframe), or C (keep separate)?
2. **Timeline?** Want this done in 1 week, 2 weeks, or just pilot quick wins first?
3. **Data persistence for hours tool?** Keep client-side only, or store uploads in SQLite?
4. **Cross-analysis priority?** How important is correlating fill rate vs. labor hours?
5. **Deployment?** Will hours tool users switch to web dashboard, or keep using standalone HTML?

Let me know and I'll start coding! 🐶
