"""Verify cumulative % calculation for putaway SLA buckets."""
buckets = [
    ('0-2 hrs',   437,  907),
    ('2-4 hrs',   270,  715),
    ('4-8 hrs',   909, 1632),
    ('8-12 hrs',  274,  380),
    ('12-24 hrs', 176,  531),
    ('24+ hrs',     0,    0),
]
total = sum(b[1] for b in buckets)
print(f'Total putaway SLA misses: {total:,}')
print()
for label, count, units in buckets:
    pct = count / total * 100 if total else 0
    bar = '#' * int(pct / 2)
    print(f'  {label:<12}  {count:>4} records  {pct:5.1f}%  {bar}')
print()
print(f'  Sum check: {sum(b[1]/total*100 for b in buckets):.1f}%  (should be 100%)')