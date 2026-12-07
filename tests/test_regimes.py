"""Tests for the convenience-yield regime hedge (owner: Tanishk Yadav). Synthetic data only, no downloads."""
import numpy as np
import pandas as pd

from src.hedge.run_regimes import regime_hedge, which_third


def synthetic(n=600, seed=1):
    """Daily prices where the true hedge ratio is 0.5, 1.0 or 1.5 depending on the third y was in the day before."""
    rng = np.random.default_rng(seed)
    idx = pd.bdate_range("2000-01-03", periods=n)
    y = pd.Series(rng.uniform(-0.5, 0.5, n), index=idx)
    cuts = np.quantile(y.iloc[:-1], [1 / 3, 2 / 3])          # one-day changes start on every row but the last
    beta = np.array([0.5, 1.0, 1.5])[which_third(y.shift(1).fillna(0.0), cuts)]
    dF = rng.normal(0, 0.05, n)
    dF[0] = 0.0
    prices = pd.DataFrame({"jet": 2 + np.cumsum(beta * dF), "ho_adj": 2 + np.cumsum(dF)}, index=idx)
    return prices, y


def test_recovers_the_ratio_of_todays_third():
    prices, y = synthetic()
    r = regime_hedge(prices, y, prices.index[-1], horizon=1, window=None)
    expected = {"low": 0.5, "middle": 1.0, "high": 1.5}[r["third"]]
    assert abs(r["h_regime"] - expected) < 1e-9
    assert 0.5 < r["h_static"] < 1.5


def test_decision_ignores_rows_after_its_date():
    prices, y = synthetic()
    as_of = prices.index[400]
    before = regime_hedge(prices, y, as_of, horizon=5, window=60)
    wild = prices.copy()
    wild.loc[wild.index > as_of] *= 50
    y_wild = y.copy()
    y_wild.loc[y_wild.index > as_of] = 99.0
    after = regime_hedge(wild, y_wild, as_of, horizon=5, window=60)
    assert before == after
