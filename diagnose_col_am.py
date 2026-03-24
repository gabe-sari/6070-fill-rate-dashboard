import pandas as pd

csv = r'C:\Users\gsarina\OneDrive - Walmart Inc\Desktop\Fill Rate\Week 7\Receipt Timing (Putaway, Drop, Live).csv'
df = pd.read_csv(csv, low_memory=False)

# Map column letters to names
cols = list(df.columns)
print('=== COLUMN LETTER MAPPING ===')
for i, col in enumerate(cols):
    letter = ''
    if i < 26:
        letter = chr(65 + i)          # A-Z
    else:
        letter = 'A' + chr(65 + (i - 26))  # AA, AB, AC...
    marker = ' <--- THIS IS AM' if letter == 'AM' else ''
    print(f'  {letter:4} | {col}{marker}')

print()
print('=== COLUMN AM VALUE ===')
am_index = 38  # AM = 26 + 12 = 38 (0-indexed)
if am_index < len(cols):
    am_col = cols[am_index]
    print(f'Column AM = "{am_col}"')
    print(f'Unique values in AM: {df[am_col].unique()}')
    print()
    print('Value counts:')
    print(df[am_col].value_counts().to_string())

print()
print(f'=== TOTAL ROWS: {len(df):,} ===')
