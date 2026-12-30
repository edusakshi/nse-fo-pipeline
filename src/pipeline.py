"""Load the raw CSV, check it, and save clean data as Parquet."""
import shutil
from pathlib import Path

import pandas as pd

REQUIRED = [
    "INSTRUMENT", "SYMBOL", "EXPIRY_DT", "STRIKE_PR", "OPTION_TYP",
    "OPEN", "HIGH", "LOW", "CLOSE", "SETTLE_PR", "CONTRACTS",
    "VAL_INLAKH", "OPEN_INT", "CHG_IN_OI", "TIMESTAMP",
]
TEXT = ["INSTRUMENT", "SYMBOL", "OPTION_TYP"]
DATES = ["EXPIRY_DT", "TIMESTAMP"]
NUMBERS = [c for c in REQUIRED if c not in TEXT + DATES]
# One contract should appear only once per trading day.
KEY = ["INSTRUMENT", "SYMBOL", "EXPIRY_DT", "STRIKE_PR", "OPTION_TYP", "TIMESTAMP"]
DATE_FORMATS = ["%d-%b-%Y", "%Y-%m-%d", "%d-%m-%Y", "%d-%b-%y", "%d/%m/%Y"]


def parse_dates(series):
    """Try known formats one by one and keep the one that reads the most rows."""
    text = series.astype("string").str.strip()
    best = None
    for fmt in DATE_FORMATS:
        parsed = pd.to_datetime(text, format=fmt, errors="coerce")
        if best is None or parsed.notna().sum() > best.notna().sum():
            best = parsed
    return best


def load(path):
    df = pd.read_csv(path)
    df.columns = df.columns.str.strip().str.upper()
    missing = [c for c in REQUIRED if c not in df.columns]
    if missing:
        raise ValueError(f"CSV is missing columns: {missing}")
    return df[REQUIRED].copy()


def clean(raw):
    """Return (clean, rejected). Every input row lands in exactly one of them."""
    df = raw.copy()
    for col in TEXT:
        df[col] = df[col].astype("string").str.strip().str.upper()
    for col in DATES:
        df[col] = parse_dates(df[col])
    for col in NUMBERS:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    reason = pd.Series("", index=df.index)

    def reject(mask, why):
        reason.loc[mask & (reason == "")] = why

    reject(df[KEY].isna().any(axis=1), "missing or unreadable key field")
    reject(df[NUMBERS].isna().any(axis=1), "missing or non-numeric value")
    reject((df[NUMBERS].drop(columns="CHG_IN_OI") < 0).any(axis=1), "negative value")
    reject(df["EXPIRY_DT"] < df["TIMESTAMP"], "expiry before trade date")
    reject(df.duplicated(subset=KEY), "duplicate contract on same day")

    bad = reason != ""
    rejected = raw[bad].assign(REASON=reason[bad])
    good = df[~bad].copy()

    # Suspicious but kept: traded contracts whose prices do not fit High/Low.
    top = good[["OPEN", "CLOSE", "LOW"]].max(axis=1)
    bottom = good[["OPEN", "CLOSE", "HIGH"]].min(axis=1)
    good["OHLC_WARNING"] = (good["CONTRACTS"] > 0) & (
        (good["HIGH"] < top) | (good["LOW"] > bottom)
    )
    good["MONTH"] = good["TIMESTAMP"].dt.strftime("%Y-%m")
    return good, rejected


def save_parquet(df, folder):
    """Write to a temporary folder first, so a failed run keeps the old data."""
    folder = Path(folder)
    temp = folder.with_name(folder.name + "_tmp")
    shutil.rmtree(temp, ignore_errors=True)
    df.to_parquet(temp, engine="pyarrow", partition_cols=["MONTH"], index=False)
    shutil.rmtree(folder, ignore_errors=True)
    temp.rename(folder)


def run(csv_path, out_dir):
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)

    raw = load(csv_path)
    good, rejected = clean(raw)
    assert len(raw) == len(good) + len(rejected), "row counts do not reconcile"

    save_parquet(good, out / "parquet")
    stored = len(pd.read_parquet(out / "parquet", columns=["CLOSE"]))
    assert stored == len(good), "Parquet row count does not match"

    rejected.to_csv(out / "rejected_rows.csv", index=False)
    daily = good.groupby("TIMESTAMP").agg(
        rows=("SYMBOL", "size"),
        symbols=("SYMBOL", "nunique"),
        contracts=("CONTRACTS", "sum"),
    )
    daily.to_csv(out / "daily_summary.csv")

    # Weekdays with no data can be holidays or real gaps: list them to verify.
    expected = pd.bdate_range(daily.index.min(), daily.index.max())
    gaps = expected.difference(daily.index)
    pd.DataFrame({"missing_weekday": gaps}).to_csv(out / "missing_dates.csv", index=False)

    parquet_bytes = sum(f.stat().st_size for f in (out / "parquet").rglob("*.parquet"))
    report = (
        f"Input rows      : {len(raw)}\n"
        f"Clean rows      : {len(good)}\n"
        f"Rejected rows   : {len(rejected)}\n"
        f"OHLC warnings   : {int(good['OHLC_WARNING'].sum())}\n"
        f"Trading days    : {len(daily)}\n"
        f"Missing weekdays: {len(gaps)} (check against NSE holidays)\n"
        f"CSV size (MB)   : {Path(csv_path).stat().st_size / 1e6:.1f}\n"
        f"Parquet (MB)    : {parquet_bytes / 1e6:.1f}\n"
    )
    (out / "quality_report.txt").write_text(report)
    print(report)
    return good
