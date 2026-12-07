"""Tests for the data build (owner: Tianze Xia). Run from the repo root: pytest -q
Needs `python -m src.data.build` to have been run once (it fills data/processed and data/raw)."""
import numpy as np
import pandas as pd
import pytest

from src.config import PRICES
from src.data.build import HO1, HO2, RAW, roll_adjust, roll_flags

needs_data = pytest.mark.skipif(not (PRICES.exists() and RAW.exists()),
                                reason="run python -m src.data.build first")


def raw(name):
    return pd.read_csv(RAW / f"{name}.csv", index_col=0, parse_dates=True).iloc[:, 0]


@pytest.fixture(scope="module")
def daily():
    return pd.read_csv(PRICES, index_col="date", parse_dates=True)


@needs_data
def test_no_duplicates_weekends_or_missing_prices(daily):
    assert daily.index.is_unique
    assert (daily.index.day_of_week < 5).all()
    assert daily[["jet", "ho"]].notna().all().all()


@needs_data
def test_eia_and_yahoo_agree_on_overlap():
    both = pd.concat([raw(HO1), raw("yahoo_HO=F")], axis=1, join="inner").loc["2024-01-02":"2024-04-05"]
    assert len(both) > 0
    assert (both.iloc[:, 0] - both.iloc[:, 1]).abs().max() <= 0.001


def test_roll_flags_unchanged_when_later_rows_added():
    idx = pd.bdate_range("2020-01-01", "2022-12-31")
    short, full = roll_flags(idx[:400]), roll_flags(idx)
    pd.testing.assert_series_equal(short, full.iloc[:400])


@needs_data
def test_roll_adjusted_changes(daily):
    """[I WRITE] On every roll day, the change in ho_adj equals contract 1 today minus contract 2 yesterday.
    On every other day it equals the change in contract 1."""
    c12 = pd.concat([raw(HO1), raw(HO2)], axis=1, join="inner").dropna()
    c12.columns = ["f1", "f2"]
    roll = roll_flags(c12.index)
    adj = roll_adjust(c12["f1"], c12["f2"], roll)
    on_roll = c12["f1"] - c12["f2"].shift(1)
    off_roll = c12["f1"].diff()
    assert np.allclose(adj.diff()[roll], on_roll[roll])
    assert np.allclose(adj.diff()[~roll].iloc[1:], off_roll[~roll].iloc[1:])
    common = daily["ho_adj"].dropna().index.intersection(adj.index)
    assert np.allclose(daily.loc[common, "ho_adj"], adj[common])


@needs_data
def test_ho_adj_filled_and_moves_with_ho_except_on_rolls(daily):
    """Inside the EIA contract 2 span, ho_adj has a value on every row, there is one roll gap per month,
    and the daily change in ho_adj is the change in ho minus that day's roll gap."""
    span = daily.loc["1994-02-08":"2024-04-05"]
    assert span["ho_adj"].notna().all()
    assert span["roll_gap"].count() == 362
    assert (span["roll_gap"].notna() == span["roll_day"]).all()
    expected = span["ho"].diff() - span["roll_gap"].fillna(0)
    assert np.allclose(span["ho_adj"].diff().iloc[1:], expected.iloc[1:])
