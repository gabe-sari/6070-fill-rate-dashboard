import pandas as pd

csv1 = r'C:\Users\gsarina\OneDrive - Walmart Inc\Desktop\Fill Rate\Week 7\RDC Fill Rate.csv'
csv2 = r'C:\Users\gsarina\OneDrive - Walmart Inc\Desktop\Fill Rate\Week 7\Putaway SLA.csv'

df_main = pd.read_csv(csv1, low_memory=False)
df_putaway = pd.read_csv(csv2, low_memory=False)

print('=== PUTAWAY SLA CSV ===')
print(f'  Total Rows:              {len(df_putaway):,}')
print(f'  Unique Miss Sub Reasons: {df_putaway["Miss Sub Reason"].unique()}')
print(f'  Sum of OBSL Miss:        {df_putaway["OBSL Miss"].sum():,}')
print()

# Timestamp format check
print('=== TIMESTAMP FORMAT ===')
print(f'  Receiving sample:  {df_putaway["Receiving Timestamp"].iloc[0]}')
print(f'  Gate In sample:    {df_putaway["Del Gate In Timestamp"].iloc[0]}')
print(f'  Putaway sample:    {df_putaway["Putaway Timestamp"].iloc[0]}')
print()

# Parse timestamps
df_putaway['rcv_ts'] = pd.to_datetime(df_putaway['Receiving Timestamp'], errors='coerce')
df_putaway['put_ts'] = pd.to_datetime(df_putaway['Putaway Timestamp'], errors='coerce')
df_putaway['gate_ts'] = pd.to_datetime(df_putaway['Del Gate In Timestamp'], errors='coerce')

# Calculate gaps
df_putaway['rcv_to_put_hrs'] = (df_putaway['put_ts'] - df_putaway['rcv_ts']).dt.total_seconds() / 3600
df_putaway['gate_to_rcv_hrs'] = (df_putaway['rcv_ts'] - df_putaway['gate_ts']).dt.total_seconds() / 3600

print('=== PUTAWAY TIMING ANALYSIS ===')
print(f'  Rows with Putaway Timestamp:     {df_putaway["put_ts"].notna().sum():,}')
print(f'  Rows WITHOUT Putaway Timestamp:  {df_putaway["put_ts"].isna().sum():,}')
print(f'  Min Rcv->Putaway (hrs):          {df_putaway["rcv_to_put_hrs"].min():.1f}')
print(f'  Max Rcv->Putaway (hrs):          {df_putaway["rcv_to_put_hrs"].max():.1f}')
print(f'  Avg Rcv->Putaway (hrs):          {df_putaway["rcv_to_put_hrs"].mean():.1f}')
print(f'  Rows over 8hr SLA:               {(df_putaway["rcv_to_put_hrs"] > 8).sum():,}')
over = df_putaway["rcv_to_put_hrs"][df_putaway["rcv_to_put_hrs"] > 8] - 8
print(f'  Avg hrs OVER 8hr SLA:            {over.mean():.1f}')
print()

print('=== GHD TYPE BREAKDOWN ===')
print(df_putaway['GHD Type CD'].value_counts().to_string())
print()

print('=== DELIVERY TYPE BREAKDOWN ===')
print(df_putaway['Delivery Type Code'].value_counts().to_string())
