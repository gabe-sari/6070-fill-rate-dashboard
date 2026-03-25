"""One-shot type introspection - runs once, saves gdp_types.json."""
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

Q = """
{
  casesView: __type(name: "CommonResponse_CasesViewDto") {
    fields { name type { name kind ofType { name } } }
  }
  casesViewDto: __type(name: "CasesViewDto") {
    fields { name type { name kind ofType { name } } }
  }
  adjMissCases: __type(name: "AdjustmentsMissCasesDTO") {
    fields { name type { name kind ofType { name } } }
  }
}
"""

print("Fetching type info from GDP GraphQL...")
r = httpx.post(
    "https://api.obsl.walmart.com/obsl/api",
    json={"query": Q, "variables": {}},
    headers=headers,
    verify=False,
    timeout=30,
)
print(f"Status: {r.status_code}")
d = r.json()
Path("gdp_types.json").write_text(json.dumps(d, indent=2))
print(json.dumps(d, indent=2))
print("\nSaved to gdp_types.json")
