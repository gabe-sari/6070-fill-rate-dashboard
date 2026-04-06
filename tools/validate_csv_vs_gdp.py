"""Row-level validator: manual GDP CSV vs GDP API fetch.

Why this exists:
- Screenshots lie.
- Pagination and filter semantics differ across DCs.

This script compares:
1) A CSV exported from GDP UI
2) A live GDP API pull (via our fetch_gdp.py)

It prints:
- record counts
- OBSL Miss sums
- key-level diff samples (only-in-csv / only-in-gdp)

Usage (Windows):
  .venv\\Scripts\\python.exe tools\\validate_csv_vs_gdp.py "C:\\path\\file.csv" --token "..."

If you omit --token, it uses SSOTOKEN env var.
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path

import pandas as pd

# Ensure repo root is importable when running from tools/
REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from fetch_gdp import fetch_all_pages, rows_to_dataframe  # noqa: E402
from services.data_processor import DataProcessor  # noqa: E402


@dataclass(frozen=True)
class Key:
    review_date: str
    item_number: str
    store_number: str


def _norm_str(v) -> str:
    if v is None:
        return ""
    try:
        if pd.isna(v):
            return ""
    except Exception:
        pass
    return str(v).strip()


def _norm_date(v) -> str:
    s = _norm_str(v)
    if not s:
        return ""
    dt = pd.to_datetime(s, errors="coerce")
    if pd.isna(dt):
        return s
    return dt.strftime("%Y-%m-%d")


def build_keys(df: pd.DataFrame) -> set[Key]:
    # These three should uniquely identify a store-level exception row.
    need = {"Review Date", "Item Number", "Store Number"}
    missing = need - set(df.columns)
    if missing:
        raise ValueError(f"CSV missing required columns: {sorted(missing)}")

    keys: set[Key] = set()
    for _, r in df.iterrows():
        keys.add(
            Key(
                review_date=_norm_date(r.get("Review Date")),
                item_number=_norm_str(r.get("Item Number")),
                store_number=_norm_str(r.get("Store Number")),
            )
        )
    return keys


def obsl_sum(df: pd.DataFrame) -> int:
    if "OBSL Miss" not in df.columns:
        return 0
    return int(pd.to_numeric(df["OBSL Miss"], errors="coerce").fillna(0).sum())


def infer_window(csv_df: pd.DataFrame) -> tuple[int, str, str]:
    if "DC Number" not in csv_df.columns:
        raise ValueError("CSV missing DC Number")
    dcs = pd.to_numeric(csv_df["DC Number"], errors="coerce").dropna().unique().tolist()
    if len(dcs) != 1:
        raise ValueError(f"Expected exactly 1 DC Number in CSV, got: {dcs}")
    dc = int(dcs[0])

    if "Review Date" not in csv_df.columns:
        raise ValueError("CSV missing Review Date")
    dates = pd.to_datetime(csv_df["Review Date"], errors="coerce").dropna()
    if dates.empty:
        raise ValueError("No parseable Review Date values")

    start = dates.min().strftime("%Y-%m-%d")
    end = dates.max().strftime("%Y-%m-%d")
    return dc, start, end


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("csv_path")
    ap.add_argument("--token", default=None)
    ap.add_argument("--sub", default="PUTAWAY SLA")
    args = ap.parse_args()

    csv_path = Path(args.csv_path)
    csv_df = pd.read_csv(csv_path)

    dc, start, end = infer_window(csv_df)
    print(f"CSV: {csv_path}")
    print(f"  DC={dc}  review_date range={start}..{end}")
    print(f"  rows={len(csv_df):,}  obsl_sum={obsl_sum(csv_df):,}")

    token = (args.token or "").strip() or (Path(".env").read_text(errors="ignore") if Path(".env").exists() else "")
    # We purposely don't parse .env here (avoid accidental secrets logging). If token isn't passed,
    # fetch_all_pages will raise a 401 with guidance.
    token = (args.token or "").strip() or __import__("os").environ.get("SSOTOKEN", "")

    # Fetch GDP API
    print("GDP API: fetching...")
    rows = fetch_all_pages(token, start, end, dc, miss_sub_reason=args.sub, miss_reason=None)
    api_df_raw = rows_to_dataframe(rows)

    # Apply same filters as dashboard (important!)
    dp = DataProcessor()
    api_df = dp.filter_data(api_df_raw, ghd_type=None, miss_reason=None, miss_sub_reason=args.sub)

    print(f"  rows={len(api_df):,}  obsl_sum={obsl_sum(api_df):,}")

    # Compare keys
    csv_keys = build_keys(csv_df)
    api_keys = build_keys(api_df)

    only_csv = csv_keys - api_keys
    only_api = api_keys - csv_keys

    print("\nKey diff (Review Date + Item Number + Store Number):")
    print(f"  only-in-CSV: {len(only_csv):,}")
    print(f"  only-in-API: {len(only_api):,}")

    def _sample(s: set[Key], n=10):
        out = list(s)[:n]
        return [k.__dict__ for k in out]

    if only_csv:
        print("\nSample only-in-CSV keys:")
        for d in _sample(only_csv):
            print(" ", d)

    if only_api:
        print("\nSample only-in-API keys:")
        for d in _sample(only_api):
            print(" ", d)

    # Optional: show date distribution differences
    if only_csv or only_api:
        print("\nDate distribution for diffs:")
        csv_dates = pd.Series([k.review_date for k in only_csv]).value_counts().sort_index()
        api_dates = pd.Series([k.review_date for k in only_api]).value_counts().sort_index()
        if not csv_dates.empty:
            print("  only-in-CSV by date:\n", csv_dates.to_string())
        if not api_dates.empty:
            print("  only-in-API by date:\n", api_dates.to_string())

    print("\nDone.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
