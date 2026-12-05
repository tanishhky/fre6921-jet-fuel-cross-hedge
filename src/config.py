"""Shared settings: sample dates, contract terms, horizons and windows used by every table. Owner: Tanishk Yadav."""
from __future__ import annotations

import pathlib

import pandas as pd

ROOT = pathlib.Path(__file__).resolve().parents[1]
PRICES = ROOT / "data" / "processed" / "daily_prices.csv"   # the interface file, see README

SAMPLE_END = pd.Timestamp("2026-12-01")    # frozen: later downloads must not change the reported numbers
SPLICE = pd.Timestamp("2024-04-05")        # last EIA NYMEX price, Yahoo HO=F is used after this date
ULSD_START = pd.Timestamp("2013-05-01")    # HO became the ULSD contract with the May 2013 delivery month

GALLONS_PER_CONTRACT = 42_000
GALLONS_PER_QUARTER = 50_000_000           # the hypothetical carrier in the proposal
HORIZONS = {"1 week": 5, "1 month": 21, "1 quarter": 63}   # trading days
WINDOWS = {"10 years": 2520, "3 years": 756}               # 10 years is the main window, 3 years a sensitivity
SCENARIO_YEARS = (2008, 2020, 2022, 2026)


def load_prices(path: pathlib.Path = PRICES) -> pd.DataFrame:
    """The interface file, indexed by date and cut at SAMPLE_END."""
    px = pd.read_csv(path, index_col="date", parse_dates=True)
    return px.loc[:SAMPLE_END]
