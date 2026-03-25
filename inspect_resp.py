"""Inspect the last API response JSON."""
import json

d    = json.load(open('tmp_resp.json', encoding='utf-8'))
recs = d['records']

print(f"Records in JSON : {len(recs):,}")
print(f"daily_trend days: {len(d['daily_trend'])}")
print(f"putaway buckets : {len(d['putaway_sla_buckets'])}")
print(f"Fields per rec  : {list(recs[0].keys())}")
print()
print("Putaway SLA buckets:")
for b in d['putaway_sla_buckets']:
    print(f"  {b['label']:<12}  count={b['count']:,}  units={b['obsl_miss_units']:,}")
print()
print("Daily trend:")
for t in d['daily_trend']:
    print(f"  {t['date']}  exceptions={t['exception_count']:,}  units={t['obsl_miss_units']:,}")
print()
print("Sample record (first):")
for k, v in recs[0].items():
    print(f"  {k:<35} {v}")