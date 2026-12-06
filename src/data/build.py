"""Step 1 data build. Owner: Tianze Xia.

Writes data/processed/daily_prices.csv and data/processed/curve.csv (see README for the columns).
Raw downloads are cached in data/raw/ so a rerun does not hit EIA/FRED/Yahoo again; delete that folder to refresh.

Run:  python -m src.data.build
"""
from __future__ import annotations

import io
import pathlib
import urllib.request

import pandas as pd

from src.config import PRICES, ROOT, SAMPLE_END, SPLICE, ULSD_START
from src.hedge.interim_data import eia_series, yahoo_front

RAW = ROOT / "data" / "raw"
CURVE = ROOT / "data" / "processed" / "curve.csv"

JET = "EER_EPJK_PF4_RGC_DPG"                  # Gulf Coast jet fuel spot, $/gal
HO1, HO2, HO4 = (f"EER_EPD2F_PE{k}_Y35NY_DPG" for k in (1, 2, 4))   # NYMEX HO contracts 1, 2, 4, $/gal
FRED = "https://fred.stlouisfed.org/graph/fredgraph.csv?id={}"
TBILL = "DTB3"                                 # 13-week bill, percent, discount basis


# ---------- downloads (scaffold) ----------

def fred_series(sid: str) -> pd.Series:
    req = urllib.request.Request(FRED.format(sid), headers={"User-Agent": "Mozilla/5.0"})
    raw = urllib.request.urlopen(req, timeout=60).read()
    df = pd.read_csv(io.BytesIO(raw), na_values=".")
    df.columns = ["date", "value"]
    df["date"] = pd.to_datetime(df["date"])
    return df.dropna().set_index("date")["value"].astype(float)


def cached(name: str, fetch) -> pd.Series:
    """Read data/raw/<name>.csv if it exists, otherwise call fetch() and save the result there."""
    path = RAW / f"{name}.csv"
    if path.exists():
        return pd.read_csv(path, index_col=0, parse_dates=True).iloc[:, 0]
    s = fetch()
    RAW.mkdir(parents=True, exist_ok=True)
    s.rename(name).to_csv(path, index_label="date")
    return s


def load_raw() -> dict[str, pd.Series]:
    return {
        "jet": cached(JET, lambda: eia_series(JET)),
        "f1": cached(HO1, lambda: eia_series(HO1)),
        "f2": cached(HO2, lambda: eia_series(HO2)),
        "f4": cached(HO4, lambda: eia_series(HO4)),
        "yahoo": cached("yahoo_HO=F", yahoo_front),
        "tbill": cached(TBILL, lambda: fred_series(TBILL)),
    }


# ---------- [I WRITE] ----------

def roll_flags(index: pd.DatetimeIndex) -> pd.Series:
    """True on the first trading day of each calendar month; False on the first row."""
    months = pd.Series(index.to_period("M"), index=index)
    flags = months != months.shift(1)
    flags.iloc[0] = False
    return flags


def roll_adjust(f1: pd.Series, f2: pd.Series, roll_day: pd.Series) -> pd.Series:
    """Contract 1 minus the running sum of all roll gaps so far (built on the EIA contract 1 and 2 dates)."""
    raise NotImplementedError  # Tianze


# ---------- build ----------

def build() -> tuple[pd.DataFrame, pd.DataFrame]:
    raw = load_raw()

    # TODO (Tianze): build daily_prices with columns
    #   jet, ho, ho_source, roll_day, roll_gap, ho_adj, post2013   (index: date)
    # and curve with columns f1, f2, f4, tbill (January 1994 to SPLICE).
    # Uses SPLICE, ULSD_START, SAMPLE_END from src.config. Weekdays only (day_of_week < 5).
    daily = ...
    curve = ...

    write(daily, curve)
    return daily, curve


# ---------- output (scaffold) ----------

def write(daily: pd.DataFrame, curve: pd.DataFrame) -> None:
    for df, path in ((daily, PRICES), (curve, CURVE)):
        path.parent.mkdir(parents=True, exist_ok=True)
        df.index.name = "date"
        df.to_csv(path)
        print(f"wrote {path.relative_to(ROOT)} : {len(df)} rows, "
              f"{df.index.min().date()} to {df.index.max().date()}")


if __name__ == "__main__":
    build()
