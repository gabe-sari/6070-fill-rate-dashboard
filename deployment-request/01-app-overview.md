# 01 — Application Overview

## Application Name
RDC Fill Rate Dashboard

## Business Justification
DC 6070 manages End-to-End (E2E) Fill Rate exceptions that directly impact
in-stock levels at Walmart stores. Currently, analyzing these exceptions
requires manually exporting CSV files from the GDP (Global Data Platform)
portal and reviewing them in Excel — a process that is time-consuming,
error-prone, and not easily shareable across the operations team.

This dashboard centralizes that analysis into a single internal web application
that any authorized team member can access via their browser.

## What the App Does

- Connects to the existing **GDP Supply Chain OBSL portal**
  (`gdp.walmart.com/supply-chain-obsl`) using each user's own Walmart SSO
  session — no separate credentials are created or stored
- Accepts a date range (weekly or specific date) and pulls fill rate exception
  records for DC 6070
- Analyzes and displays:
  - **Exception records** — Item, description, review date, OBSL miss units
  - **Miss Reasons** — DC OPS, RDC Workload, Receipt Timing (with sub-reasons)
  - **GHD Type** — Breakpack vs Conveyable
  - **SLA Analysis** — Unload SLA (Drop 48 hr / Live 4 hr), Putaway SLA (8 hr)
  - **Timestamp gaps** — Gate-In → Receiving → Putaway with average gap
  - **Hours missed** — How far past each SLA deadline items fell on average
- Supports CSV upload as an alternative to live API fetch
- All analysis runs server-side; the browser only displays results

## Who Uses It

| Role | Usage |
|---|---|
| DC Operations Managers | Weekly fill rate exception review |
| Supply Chain Analysts | Root cause analysis by miss reason |
| RDC Workload Team | Identify workload completion misses |
| Leadership | High-level summary metrics and trends |

## Current State vs Future State

| Current | With This App |
|---|---|
| Manual CSV export from GDP | Automated pull via GDP API |
| Excel pivot tables per person | Shared web dashboard, same data for all |
| No SLA breach tracking | Automatic SLA gap calculation |
| Analysis takes 30-60 min/week | Analysis completes in under 60 seconds |

## Data Sensitivity

All data accessed is **internal Walmart supply chain operational data**
(fill rates, item numbers, DC timestamps). It does **not** contain:
- Customer PII
- HIPAA / patient data
- Financial / payment data
- Associate personal information

Data classification: **Walmart Internal — General Business**