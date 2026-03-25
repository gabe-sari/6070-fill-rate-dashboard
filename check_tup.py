"""Inspect TUP Snapshot Ts distribution across sub-reasons."""
import pandas as pd

CSV = r"C:\Users\gsarina\OneDrive - Walmart Inc\Desktop\Fill Rate\Week 7\RDC Fill Rate.csv"
df  = pd.read_csv(CSV)

has_tup  = df['Tup Snapshot Ts'].notna().sum()
no_tup   = df['Tup Snapshot Ts'].isna().sum()
total    = len(df)

print(f"Total rows     : {total:,}")
print(f"Has TUP value  : {has_tup:,}  ({has_tup/total*100:.1f}%)")
print(f"No TUP (null)  : {no_tup:,}  ({no_tup/total*100:.1f}%)")
print(f"Sample TUP ts  : {df['Tup Snapshot Ts'].dropna().head(3).tolist()}")
print()

print("TUP presence by Miss Sub Reason:")
grouped = df.groupby('Miss Sub Reason')['Tup Snapshot Ts'].agg(
    total='count',
    has_tup=lambda x: x.notna().sum()
).reset_index()
grouped['pct'] = grouped['has_tup'] / grouped['total'] * 100
for _, row in grouped.iterrows():
    print(f"  {str(row['Miss Sub Reason']):<35}  "
          f"{int(row['has_tup']):>5} / {int(row['total']):>5} have TUP  "
          f"({row['pct']:.1f}%)")