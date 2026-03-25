"""Test the itemMissedCases GraphQL query with correct payload."""
import httpx
import json
import warnings
warnings.filterwarnings("ignore")
from dotenv import dotenv_values
from pathlib import Path

token = dotenv_values(Path(__file__).parent / ".env")["SSOTOKEN"]
headers = {
    "authority": "api.obsl.walmart.com",
    "accept": "*/*",
    "content-type": "application/json",
    "origin": "https://gdp.walmart.com",
    "referer": "https://gdp.walmart.com/",
    "ssotoken": token,
}

# itemMissedCases uses CommonTrendRequestInput
# which has: globalFilter, tableRequest, view, hierarchy, periodType, requestId
QUERY = """
query itemMissedCases($commonTrendRequest: CommonTrendRequestInput) {
  itemMissedCases(commonTrendRequest: $commonTrendRequest) {
    datas {
      reviewDate
      itemNumber
      itemDesc
      dcNumber
      missGroup
      missReason
      missSubReason
      missedCases
      poNumber
      vendorName
      vendorNumber
      departmentNumber
      departmentDesc
      obslMiss
    }
  }
}
"""

VARIABLES = {
    "commonTrendRequest": {
        "view": "RDC",
        "globalFilter": {
            "reviewDate": ["2026-03-14", "2026-03-20"],
            "dcNumber":   [{"label": "6070", "value": 6070}],
            "missGroupMetric": [{"label": "DC Fill Rate", "value": "DC"}],
            "missGroup":  [],
            "missReason": [],
            "missSubReason": [],
            "packType":   [],
            "channel":    [],
        },
        "tableRequest": {
            "pageNo":       1,
            "rowsPerPage":  20,
            "sortKey":      "",
            "sortDirection": "ASC",
            "searchFilter": [],
        },
        "hierarchy":  None,
        "periodType": None,
        "requestId":  "",
    }
}

print("Calling itemMissedCases...")
r = httpx.post(
    "https://api.obsl.walmart.com/obsl/api",
    json={"query": QUERY, "variables": VARIABLES},
    headers=headers,
    verify=False,
    timeout=30,
)
print(f"Status: {r.status_code}")
d = r.json()
Path("gdp_item_missed_test.json").write_text(json.dumps(d, indent=2))
print(json.dumps(d, indent=2)[:3000])
if d.get("errors"):
    print("ERRORS:", d["errors"])
