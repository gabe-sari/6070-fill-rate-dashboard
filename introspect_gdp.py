"""Full GDP GraphQL schema introspection.

Goal: find which query/type returns store-level fields matching CSV columns:
  Store Number, Receiving Timestamp, Del Gate In Timestamp,
  Putaway Timestamp, GHD Type CD, Delivery Type Code, Load ID, etc.
"""
import json, httpx, warnings
warnings.filterwarnings("ignore")
from pathlib import Path
from dotenv import dotenv_values

token = dotenv_values(Path(__file__).parent / ".env")["SSOTOKEN"]
headers = {
    "authority": "api.obsl.walmart.com", "accept": "*/*",
    "content-type": "application/json",
    "origin": "https://gdp.walmart.com",
    "referer": "https://gdp.walmart.com/",
    "ssotoken": token,
}

# ── Step 1: List all root queries ───────────────────────────────────────────────
ROOT_QUERIES = """
{
  __schema {
    queryType { fields { name description args { name type { name kind ofType { name } } } } }
  }
}
"""
print("=" * 70)
print("ALL AVAILABLE GDP GRAPHQL QUERIES")
print("=" * 70)
r = httpx.post("https://api.obsl.walmart.com/obsl/api",
               json={"query": ROOT_QUERIES}, headers=headers,
               verify=False, timeout=30)
qfields = r.json()["data"]["__schema"]["queryType"]["fields"]
for qf in qfields:
    args = [a["name"] for a in qf["args"]]
    print(f"  {qf['name']:<40} args={args}")

query_names = [qf["name"] for qf in qfields]

# ── Step 2: Enumerate ALL types and their fields ──────────────────────────────
ALL_TYPES = """
{
  __schema {
    types {
      name
      kind
      fields { name type { name kind ofType { name kind ofType { name } } } }
    }
  }
}
"""
r2 = httpx.post("https://api.obsl.walmart.com/obsl/api",
                json={"query": ALL_TYPES}, headers=headers,
                verify=False, timeout=30)
types_data = r2.json()["data"]["__schema"]["types"]

# Only look at OBJECT types (not built-ins)
object_types = [
    t for t in types_data
    if t["kind"] == "OBJECT"
    and not t["name"].startswith("__")
    and t.get("fields")
]

print()
print("=" * 70)
print("GDP OBJECT TYPES + FIELDS")
print("=" * 70)

# CSV fields we care about mapping
CSV_KEYWORDS = [
    "store", "receiving", "gate", "putaway", "ghd", "delivery",
    "load", "timestamp", "receipt", "slot", "void", "capping",
    "origin", "shipment", "mabd", "prelabel",
]

for t in object_types:
    field_names = [f["name"].lower() for f in t["fields"]]
    # Check if any CSV keyword appears in this type's fields
    hits = [kw for kw in CSV_KEYWORDS if any(kw in fn for fn in field_names)]
    if hits:
        print(f"\n[{t['name']}]  (matches: {hits})")
        for f in t["fields"]:
            type_name = (
                f["type"].get("name")
                or (f["type"].get("ofType") or {}).get("name")
                or str(f["type"])
            )
            print(f"  {f['name']:<45} : {type_name}")

Path("gdp_schema_full.json").write_text(
    json.dumps({"queries": query_names, "types": [
        {"name": t["name"], "fields": [f["name"] for f in t["fields"]]}
        for t in object_types
    ]}, indent=2)
)
print("\nFull schema saved to gdp_schema_full.json")
