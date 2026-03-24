import pandas as pd

df = pd.read_csv(
    r'C:\Users\gsarina\OneDrive - Walmart Inc\Desktop\Fill Rate\Week 7\RDC Fill Rate.csv',
    low_memory=False
)

print('=== TOTAL ROWS IN CSV ===')
print(f'  {len(df):,} rows (each row = 1 item-store miss exception)')

print()
print('=== MISS REASON COUNTS ===')
print(df['Miss Reason'].value_counts().to_string())

print()
print('=== MISS SUB REASON COUNTS ===')
print(df['Miss Sub Reason'].value_counts().to_string())

print()
print('=== UNIQUE MISS SUB REASONS ===')
for v in df['Miss Sub Reason'].unique():
    print(f'  [{v}]')

print()
putaway_rows = df[df['Miss Sub Reason'].str.upper().str.contains('PUTAWAY', na=False)]
print(f'=== ROWS WITH PUTAWAY IN SUB REASON: {len(putaway_rows):,} ===')

print()
print('=== OBSL MISS COLUMN BREAKDOWN ===')
print(f'  Sum of OBSL Miss:            {df["OBSL Miss"].sum():,}  (total units missed)')
print(f'  Count of rows:               {len(df):,}  (total exception records)')
print(f'  Rows with OBSL Miss >= 1:    {len(df[df["OBSL Miss"] >= 1]):,}')
