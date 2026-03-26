import sys, csv
from collections import Counter
sys.stdout.reconfigure(encoding='utf-8')
path = r'C:\Users\gsarina\OneDrive - Walmart Inc\Desktop\Fill Rate\Week 7\RDC Fill Rate.csv'
with open(path, encoding='utf-8-sig') as f:
    reader = csv.DictReader(f)
    cols = list(reader.fieldnames or [])
    print('=== All columns ===', flush=True)
    for i, c in enumerate(cols):
        print(f'  {i:2}: {repr(c)}', flush=True)
    all_rows = list(reader)

# Find Channel col
channel_cols = [c for c in cols if 'channel' in c.lower()]
print(f'\nChannel cols found: {channel_cols}', flush=True)
for cc in channel_cols:
    vals = Counter(r[cc] for r in all_rows)
    print(f'  Unique values in {repr(cc)}: {dict(vals)}', flush=True)

# Also check rows where miss sub reason is UNLOAD SLA DROP
drop_rows = [r for r in all_rows if 'UNLOAD SLA DROP' in str(r.get('Miss Sub Reason','')).upper()]
print(f'\nRows with UNLOAD SLA DROP: {len(drop_rows)}', flush=True)
if drop_rows and channel_cols:
    for cc in channel_cols:
        vals = Counter(r[cc] for r in drop_rows)
        print(f'  Channel values in DROP rows: {dict(vals)}', flush=True)
print('Done', flush=True)
