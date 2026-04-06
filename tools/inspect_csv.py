import sys
from pathlib import Path

import pandas as pd


def main() -> int:
    if len(sys.argv) != 2:
        print("Usage: python tools/inspect_csv.py <path-to-csv>")
        return 2

    path = Path(sys.argv[1])
    if not path.exists():
        print(f"File not found: {path}")
        return 2

    df = pd.read_csv(path)
    print(f"File: {path}")
    print(f"Rows: {len(df):,}")
    print(f"Columns ({len(df.columns)}): {list(df.columns)}")

    # DC number
    dc_cols = [c for c in df.columns if "dc" in c.lower() and "number" in c.lower()]
    for c in dc_cols:
        vals = df[c].dropna().unique().tolist()
        print(f"DC column: {c} | uniques: {vals[:10]}{' ...' if len(vals) > 10 else ''}")

    # Review Date
    review_cols = [c for c in df.columns if c.strip().lower() in {"review date", "review_date"}]
    if review_cols:
        c = review_cols[0]
        s = pd.to_datetime(df[c], errors="coerce")
        print(f"Review Date column: {c} | min={s.min()} max={s.max()} nulls={int(s.isna().sum()):,}")
    else:
        print("Review Date column: not found")

    # OBSL Miss
    obsl_cols = [c for c in df.columns if c.strip().lower() in {"obsl miss", "obsl_miss"}]
    if obsl_cols:
        c = obsl_cols[0]
        obsl = pd.to_numeric(df[c], errors="coerce").fillna(0)
        print(f"OBSL Miss column: {c} | sum={obsl.sum():,}")
    else:
        print("OBSL Miss column: not found")

    # Miss Sub Reason
    msr_cols = [c for c in df.columns if c.strip().lower() in {"miss sub reason", "miss_sub_reason"}]
    if msr_cols:
        c = msr_cols[0]
        vc = df[c].dropna().astype(str).str.upper().str.strip().value_counts().head(20)
        print(f"Miss Sub Reason column: {c} | top values:\n{vc.to_string()}")
    else:
        print("Miss Sub Reason column: not found")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
