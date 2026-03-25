"""Check if storeItems GDP query returns store-level data."""
import warnings, json, httpx
warnings.filterwarnings("ignore")
from pathlib import Path
from dotenv import dotenv_values

token = dotenv_values(Path(__file__).parent / ".env")["SSOTOKEN"]
headers = {"authority": "api.obsl.walmart.com", "accept": "*/*",
           "content-type": "application/json",
           "origin": "https://gdp.walmart.com",
           "referer": "https://gdp.walmart.com/",
           "ssotoken": token}

# First: what fields does storeItems actually return?
INTROSPECT = """
{
  casesViewDto: __type(name: "CasesViewDto") {
    fields { name type { name kind ofType { name } } }
  }
}
"""
r = httpx.post("https://api.obsl.walmart.com/obsl/api",
               json={"query": INTROSPECT, "variables": {}},
               headers=headers, verify=False, timeout=30)
d = r.json()
fields = [(f["name"]) for f in d["data"]["casesViewDto"]["fields"]]
print("CasesViewDto fields:", fields)
has_store = "storeNumber" in fields
print("Has storeNumber:", has_store)

# Now try storeItems with pageNo=1 and small page - look at what comes back
STORE_QUERY = """
query storeItems($commonTrendRequest: CommonTrendRequestInput) {
  storeItems(commonTrendRequest: $commonTrendRequest) {
    datas {
      reviewDate itemNumber itemDesc dcNumber storeNumber
      missGroup missReason missSubReason missedCases poNumber
    }
  }
}
"""
VARS = {
    "commonTrendRequest": {
        "view": "RDC", "requestId": "",
        "globalFilter": {
            "reviewDate": ["2026-03-20", "2026-03-20"],
            "dcNumber":   [{"label": "6070", "value": 6070}],
            "missGroupMetric": [{"label": "DC Fill Rate", "value": "DC"}],
            "missSubReason": [{"label": "PUTAWAY SLA", "value": "PUTAWAY SLA"}],
            "missReason": [], "missGroup": [], "packType": [],
            "channel": [], "network": [], "dcRegion": [], "dcType": [],
        },
        "tableRequest": {"pageNo": 1, "rowsPerPage": 100,
                         "sortKey": "", "sortDirection": "ASC", "searchFilter": []},
    }
}

print("\nTrying storeItems query for 2026-03-20, PUTAWAY SLA...")
r2 = httpx.post("https://api.obsl.walmart.com/obsl/api",
                json={"query": STORE_QUERY, "variables": VARS},
                headers=headers, verify=False, timeout=30)
d2 = r2.json()
Path("gdp_storeitems_test.json").write_text(json.dumps(d2, indent=2))
if d2.get("errors"):
    print("GQL errors:", d2["errors"][0]["message"][:200])
datas = (d2.get("data") or {}).get("storeItems", {}).get("datas") or []
print(f"storeItems rows returned: {len(datas)}")
if datas:
    print("Sample row:", json.dumps(datas[0], indent=2))
    has_store_num = any(r.get("storeNumber") is not None for r in datas)
    print("Has store-level data:", has_store_num)
