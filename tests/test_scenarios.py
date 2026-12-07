"""Tests for the scenario engine (owner: Rohit Kakumani). Run from the repo root: pytest -q"""
import numpy as np
import pandas as pd
import pytest

from src.hedge import estimate_hedge_ratio
from src.scenarios.engine import contracts, fuel_bill, margin_path, quarter_dates, scenario_quarter


def synthetic(n=1500, seed=3):
    """Random-walk futures and a spot price that follows them with some basis noise."""
    rng = np.random.default_rng(seed)
    dF = rng.normal(0, 0.03, n)
    dS = 0.9 * dF + rng.normal(0, 0.012, n)
    idx = pd.bdate_range("2010-01-04", periods=n)
    return pd.DataFrame({"jet": 3 + np.cumsum(dS), "ho": 3 + np.cumsum(dF)}, index=idx)


def test_contracts_rounds_to_whole_contracts():
    assert contracts(0.0) == 0
    assert contracts(1.0) == 1190      # 50,000,000 / 42,000 = 1190.48


def test_fuel_bill_by_hand():
    # spot 3.00 $/gal, futures up 0.30 $/gal, 1,000 contracts
    # 50,000,000 * 3.00 - 1,000 * 42,000 * 0.30 = 150,000,000 - 12,600,000
    assert fuel_bill(3.00, 2.50, 2.80, 1000) == pytest.approx(137_400_000)


def test_margin_path_three_days_by_hand():
    # futures 2.50 -> 2.40 -> 2.45 -> 2.60 $/gal, 100 contracts (4,200,000 gallons)
    # daily cash: -420,000, +210,000, +630,000 ; running sum: -420,000, -210,000, +420,000
    F = pd.Series([2.50, 2.40, 2.45, 2.60])
    path, worst_call = margin_path(F, 100)
    assert list(path.round(2)) == [-420_000.0, -210_000.0, 420_000.0]
    assert worst_call == pytest.approx(420_000)


def test_margin_path_no_call_when_prices_only_rise():
    path, worst_call = margin_path(pd.Series([2.00, 2.10, 2.20]), 100)
    assert worst_call == 0.0


def test_hedge_decision_ignores_prices_after_the_hedge_date():
    """No lookahead: wild prices after the hedge date leave h and the contract count unchanged."""
    px = synthetic()
    hedge_date, close_date = quarter_dates(px, 2014, 1, "ho")

    wild = px.copy()
    after = wild.index > hedge_date
    rng = np.random.default_rng(99)
    wild.loc[after, "jet"] = 50 + rng.normal(0, 5, after.sum())
    wild.loc[after, "ho"] = -20 + rng.normal(0, 5, after.sum())

    a = estimate_hedge_ratio(px, hedge_date, horizon=63, window=40, fut="ho")
    b = estimate_hedge_ratio(wild, hedge_date, horizon=63, window=40, fut="ho")
    assert a.h == b.h
    assert contracts(a.h) == contracts(b.h)

    base_rows = scenario_quarter(px, 2014, 1, "ho")
    wild_rows = scenario_quarter(wild, 2014, 1, "ho")
    for r0, r1 in zip(base_rows, wild_rows):
        assert r0["hedge_date"] == r1["hedge_date"]
        assert r0["hedge_ratio"] == r1["hedge_ratio"]
        assert r0["contracts"] == r1["contracts"]
