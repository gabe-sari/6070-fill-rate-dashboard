"""Check row counts per sub-reason via operationsMissedCases."""
import httpx, warnings, json
warnings.filterwarnings("ignore")
from dotenv import dotenv_values
from pathlib import Path

token = dotenv_values(Path(__file__).parent / ".env")["SSOTOKEN"]
headers = {
    "authority": "api.obsl.walmart.com", "accept": "*/*",
    "content-type": "application/json",
    "origin": "https://gdp.walmart.com",
    "referer": "https://gdp.walmart.com/",
    "ssotoken": token,
}

# Single-field probe - just fetch count (first page only)
COUNT_QUERY = """
query operationsMissedCases($commonTrendRequest: CommonTrendRequestInput) {
  operationsMissedCases(commonTrendRequest: $commonTrendRequest) {
    datas { reviewDate missSubReason obslMiss }
  }
}
"""

SUB_REASONS = [
    "PUTAWAY SLA",
    "UNLOAD SLA DROP",
    "UNLOAD SLA LIVE",
    "RDC WORKLOAD NOT COMPLETE",
    "RDC VOIDS",
    "DC OPS",
    # empty = ALL sub-reasons
    None,
]

print("Probing row counts per sub-reason (page 1 only, 10k cap)")
print(f"Date range: 2026-03-14 to 2026-03-20  |  DC 6070")
print("=" * 65)

for sr in SUB_REASONS:
    sub_filter = [{"label": sr, "value": sr}] if sr else []
    variables = {
        "commonTrendRequest": {
            "view": "RDC", "requestId": "",
            "globalFilter": {
                "reviewDate": ["2026-03-14", "2026-03-20"],
                "dcNumber":   [{"label": "6070", "value": 6070}],
                "missGroupMetric": [{"label": "DC Fill Rate", "value": "DC"}],
                "missSubReason": sub_filter,
                "missReason": [], "missGroup": [], "packType": [],
                "channel": [], "network": [], "dcRegion": [], "dcType": [],
            },
            "tableRequest": {
                "pageNo": 1, "rowsPerPage": 10000,
                "sortKey": "", "sortDirection": "ASC", "searchFilter": [],
            },
        }
    }
    r = httpx.post("https://api.obsl.walmart.com/obsl/api",
                   json={"query": COUNT_QUERY, "variables": variables},
                   headers=headers, verify=False, timeout=45)
    rows = (r.json().get("data") or {}).get("operationsMissedCases", {}).get("datas") or []
    label = sr or "ALL (no filter)"
    note = " [MAXED OUT - more pages exist!]" if len(rows) == 10000 else ""
    print(f"  {label:<35}: {len(rows):>6,} rows{note}")
