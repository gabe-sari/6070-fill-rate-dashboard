"""Validate item+date grouping logic against the raw CSV."""
import pandas as pd

CSV = r"C:\Users\gsarina\OneDrive - Walmart Inc\Desktop\Fill Rate\Week 7\Putaway SLA.csv"
df = pd.read_csv(CSV)

total_rows  = len(df)
grouped     = df.groupby(["Item Number", "Review Date"], dropna=False)
item_events = len(grouped)
multi_day   = df.groupby("Item Number")["Review Date"].nunique()
spans_days  = (multi_day > 1).sum()

top5 = (
    df.groupby(["Item Number", "Item Description"])["OBSL Miss"]
    .sum()
    .sort_values(ascending=False)
    .head(5)
)

print(f"Store-level rows     : {total_rows:,}")
print(f"Item events (grouped): {item_events:,}  (Item # + Review Date)")
print(f"Items on 2+ days     : {spans_days}")
print()
print("Top 5 items by total OBSL Miss:")
for (item, desc), miss in top5.items():
    days = multi_day.get(item, 1)
    print(f"  {item}  {str(desc)[:35]:<35}  {miss:>5} units  {days} day(s)")