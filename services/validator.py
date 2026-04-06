from __future__ import annotations

from dataclasses import dataclass

import pandas as pd


@dataclass(frozen=True)
class RowKey:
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


def build_keys(df: pd.DataFrame) -> set[RowKey]:
    required = {"Review Date", "Item Number", "Store Number"}
    missing = required - set(df.columns)
    if missing:
        raise ValueError(f"Missing columns: {sorted(missing)}")

    keys: set[RowKey] = set()
    for _, r in df.iterrows():
        keys.add(
            RowKey(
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


def infer_dc_and_window(df: pd.DataFrame) -> tuple[int, str, str]:
    if "DC Number" not in df.columns:
        raise ValueError("CSV missing DC Number")
    dcs = pd.to_numeric(df["DC Number"], errors="coerce").dropna().unique().tolist()
    if len(dcs) != 1:
        raise ValueError(f"Expected exactly 1 DC Number in CSV, got: {dcs}")
    dc = int(dcs[0])

    if "Review Date" not in df.columns:
        raise ValueError("CSV missing Review Date")
    dates = pd.to_datetime(df["Review Date"], errors="coerce").dropna()
    if dates.empty:
        raise ValueError("No parseable Review Date values")

    start = dates.min().strftime("%Y-%m-%d")
    end = dates.max().strftime("%Y-%m-%d")
    return dc, start, end


def diff_report(csv_df: pd.DataFrame, gdp_df: pd.DataFrame, sample_n: int = 25) -> dict:
    csv_keys = build_keys(csv_df)
    gdp_keys = build_keys(gdp_df)

    only_csv = sorted(csv_keys - gdp_keys, key=lambda k: (k.review_date, k.item_number, k.store_number))
    only_gdp = sorted(gdp_keys - csv_keys, key=lambda k: (k.review_date, k.item_number, k.store_number))

    def pack(keys):
        return [
            {"review_date": k.review_date, "item_number": k.item_number, "store_number": k.store_number}
            for k in keys[:sample_n]
        ]

    return {
        "csv": {"rows": int(len(csv_df)), "obsl_sum": obsl_sum(csv_df)},
        "gdp": {"rows": int(len(gdp_df)), "obsl_sum": obsl_sum(gdp_df)},
        "diff": {
            "only_in_csv": {"count": len(only_csv), "sample": pack(only_csv)},
            "only_in_gdp": {"count": len(only_gdp), "sample": pack(only_gdp)},
        },
    }
