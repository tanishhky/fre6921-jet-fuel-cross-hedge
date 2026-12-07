"""Hedge ratios by convenience-yield regime. Owner: Tanishk Yadav.

The implied convenience yield y (Tianze's data/processed/convenience_yield.csv) tells us how tight the
distillate market is. Every past change is put in the low, middle or high third of y, using y on the day the
change started, and a separate minimum-variance hedge ratio is fitted in each third. On a decision date the
hedge uses the ratio for the third that today's y falls in. The cut-offs between thirds come from the
estimation window only, so a decision never sees a value of y from after its date. If today's third has
fewer than MIN_CHANGES changes in the window, the decision falls back to the ordinary (static) ratio.

The storage cost u shifts every y by the same amount, so the thirds, and everything here, are the same
for any u.

Writes results/regime_in_sample.csv (h* in each third over the whole 1994 to 2024 span, cut-offs from the
whole span, so descriptive only), results/regime_out_of_sample.csv (rolling ten-year window: one-to-one vs
static h* vs regime h*, averaged over start days, with a bootstrap interval for regime minus static) and
figures/regime_hedge_ratios.png.

Run:  python -m src.hedge.run_regimes   (after src.data.build and src.diagnostics.convenience_yield)
"""
from __future__ import annotations

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src.config import HORIZONS, ROOT, WINDOWS, load_prices

from .engine import SPOT, changes, hedge_effectiveness, ols_hedge_ratio, visible

YIELD = ROOT / "data" / "processed" / "convenience_yield.csv"
THIRDS = ("low", "middle", "high")
MIN_CHANGES = 8
SERIES = {"roll-adjusted": "ho_adj", "quoted": "ho"}
COLORS = {"low": "#257de0", "middle": "#f47230", "high": "#00b894"}


def load_yield(path=YIELD) -> pd.Series:
    return pd.read_csv(path, index_col="date", parse_dates=True)["y"].dropna().sort_index()


def which_third(y, cuts) -> np.ndarray:
    """0, 1 or 2: at or below the first cut-off, up to the second, above the second."""
    return np.searchsorted(cuts, np.asarray(y, float), side="left")


def tagged_changes(prices: pd.DataFrame, y: pd.Series, as_of, horizon: int, window: int | None,
                   spot: str = SPOT, fut: str = "ho_adj") -> pd.DataFrame:
    """The window's non-overlapping changes, each with y on the day it started (last y on or before it)."""
    as_of = pd.Timestamp(as_of)
    past = visible(prices, as_of)[[spot, fut]].dropna()
    ch = changes(prices, horizon, as_of, spot, fut)
    if window is not None:
        ch = ch.iloc[-window:]
    starts = past.index[past.index.get_indexer(ch.index) - horizon]
    seen = y.loc[:as_of]
    ch["y_start"] = seen.reindex(starts, method="ffill").to_numpy()
    return ch.dropna()


def regime_hedge(prices: pd.DataFrame, y: pd.Series, as_of, horizon: int, window: int | None,
                 spot: str = SPOT, fut: str = "ho_adj", min_changes: int = MIN_CHANGES) -> dict:
    """The static and the regime hedge ratio a decision on `as_of` would set."""
    as_of = pd.Timestamp(as_of)
    ch = tagged_changes(prices, y, as_of, horizon, window, spot, fut)
    assert ch.index.max() <= as_of, "lookahead: a change ending after the decision date was used"
    cuts = np.quantile(ch["y_start"], [1 / 3, 2 / 3])
    y_now = float(y.loc[:as_of].iloc[-1])
    k = int(which_third(y_now, cuts))
    static = ols_hedge_ratio(ch["dS"], ch["dF"])[0]
    same = ch[which_third(ch["y_start"], cuts) == k]
    h = ols_hedge_ratio(same["dS"], same["dF"])[0] if len(same) >= min_changes else static
    return dict(as_of=as_of, third=THIRDS[k], y_now=y_now, cut_low=float(cuts[0]), cut_high=float(cuts[1]),
                n_third=len(same), h_static=static, h_regime=h)


def rolling_regimes(prices: pd.DataFrame, y: pd.Series, horizon: int, window: int, spot: str = SPOT,
                    fut: str = "ho_adj", offset: int = 0) -> pd.DataFrame:
    """Same decision grid as rolling_out_of_sample: set both hedges on each date, then read the next horizon."""
    px = prices[[spot, fut]].dropna()
    dates = px.index
    rows = []
    for i in range(window * horizon + offset, len(px) - horizon, horizon):
        r = regime_hedge(px, y, dates[i], horizon, window, spot, fut)
        j = i + horizon
        r.update(realised_end=dates[j], dS=px[spot].iat[j] - px[spot].iat[i], dF=px[fut].iat[j] - px[fut].iat[i])
        rows.append(r)
    return pd.DataFrame(rows).set_index("as_of")


def regime_gain_ci(o: pd.DataFrame, n_boot: int = 2000, seed: int = 6921, level: float = 0.95):
    """Bootstrap interval for (variance removed by the regime hedge) minus (by the static hedge)."""
    rng = np.random.default_rng(seed)
    none = o["dS"].to_numpy()
    static = none - o["h_static"].to_numpy() * o["dF"].to_numpy()
    regime = none - o["h_regime"].to_numpy() * o["dF"].to_numpy()
    stats = []
    for _ in range(n_boot):
        k = rng.integers(0, len(o), len(o))
        stats.append((np.var(static[k], ddof=1) - np.var(regime[k], ddof=1)) / np.var(none[k], ddof=1))
    return tuple(float(q) for q in np.quantile(stats, [(1 - level) / 2, 1 - (1 - level) / 2]))


def in_sample(p: pd.DataFrame, y: pd.Series) -> pd.DataFrame:
    rows = []
    for name, hz in HORIZONS.items():
        for label, fut in SERIES.items():
            ch = tagged_changes(p, y, p.index[-1], hz, None, fut=fut)
            cuts = np.quantile(ch["y_start"], [1 / 3, 2 / 3])
            third = which_third(ch["y_start"], cuts)
            h_all, se_all, r2_all, n_all = ols_hedge_ratio(ch["dS"], ch["dF"])
            rows.append({"horizon": name, "series": label, "third of y": "all", "y from": ch["y_start"].min(),
                         "y to": ch["y_start"].max(), "changes": n_all, "h*": h_all, "s.e.": se_all,
                         "R squared": r2_all})
            for k, t in enumerate(THIRDS):
                g = ch[third == k]
                h, se, r2, n = ols_hedge_ratio(g["dS"], g["dF"])
                rows.append({"horizon": name, "series": label, "third of y": t, "y from": g["y_start"].min(),
                             "y to": g["y_start"].max(), "changes": n, "h*": h, "s.e.": se, "R squared": r2})
    return pd.DataFrame(rows)


def out_of_sample(p: pd.DataFrame, y: pd.Series, window_name: str = "10 years") -> pd.DataFrame:
    rows = []
    for name, hz in HORIZONS.items():
        window = WINDOWS[window_name] // hz
        for label, fut in SERIES.items():
            runs = [rolling_regimes(p, y, hz, window, fut=fut, offset=k) for k in range(hz)]
            he = pd.DataFrame([{"1:1": hedge_effectiveness(o["dS"], o["dF"], 1.0),
                                "static": hedge_effectiveness(o["dS"], o["dF"], o["h_static"]),
                                "regime": hedge_effectiveness(o["dS"], o["dF"], o["h_regime"])} for o in runs])
            first = runs[0]
            lo, hi = regime_gain_ci(first)
            gain = he["regime"] - he["static"]
            rows.append({"horizon": name, "window": window_name, "series": label, "start days": hz,
                         "decisions (first start day)": len(first),
                         "first decision": str(first.index.min().date()),
                         "last realised": str(first["realised_end"].max().date()),
                         "HE of 1:1 mean": he["1:1"].mean(), "HE of static h* mean": he["static"].mean(),
                         "HE of regime h* mean": he["regime"].mean(),
                         "regime minus static mean": gain.mean(), "regime minus static low": gain.min(),
                         "regime minus static high": gain.max(),
                         "regime minus static CI low": lo, "regime minus static CI high": hi,
                         "start days where regime wins": int((gain > 0).sum()),
                         "decisions on the static fallback": int((first["n_third"] < MIN_CHANGES).sum())})
            print(f"{name:9s} {label:13s} static {he['static'].mean():.3f}  regime {he['regime'].mean():.3f}  "
                  f"gain {gain.mean():+.4f} [{lo:+.4f}, {hi:+.4f}]")
    return pd.DataFrame(rows)


def plot(ins: pd.DataFrame, path) -> None:
    """In-sample h* in each third of y, roll-adjusted series, with two standard errors either side."""
    t = ins[(ins["series"] == "roll-adjusted") & (ins["third of y"] != "all")]
    fig, ax = plt.subplots(figsize=(7.5, 4))
    for j, third in enumerate(THIRDS):
        r = t[t["third of y"] == third]
        x = np.arange(len(r)) + (j - 1) * 0.2
        ax.vlines(x, r["h*"] - 2 * r["s.e."], r["h*"] + 2 * r["s.e."], color=COLORS[third], lw=2)
        ax.plot(x, r["h*"], "o", ms=8, color=COLORS[third], label=f"{third} convenience yield",
                markeredgecolor="white", markeredgewidth=1.5)
    ax.axhline(1.0, color="#999999", lw=1, ls="--")
    ax.text(-0.45, 1.0, "one-to-one", va="bottom", ha="left", fontsize=8, color="#666666")
    ax.set_xticks(range(len(HORIZONS)), list(HORIZONS))
    ax.set_ylabel("h* (gal of HO per gal of jet fuel)", color="#666666")
    ax.set_title("Minimum-variance hedge ratio by third of the implied convenience yield,\n"
                 "roll-adjusted HO, 1994 to 2024, line = two standard errors", fontsize=10, color="#191919")
    ax.grid(axis="y", color="#e6e6e6", lw=0.8)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.tick_params(colors="#666666")
    ax.legend(frameon=False, fontsize=9, loc="lower left")
    fig.tight_layout()
    fig.savefig(path, dpi=200)


def main() -> None:
    y = load_yield()
    px = load_prices()
    p = px.loc[px["ho_adj"].first_valid_index():px["ho_adj"].last_valid_index()]
    print(f"sample {p.index[0].date()} to {p.index[-1].date()}, convenience yield on {len(y)} days")
    res = ROOT / "results"
    res.mkdir(exist_ok=True)
    ins = in_sample(p, y)
    ins.to_csv(res / "regime_in_sample.csv", index=False)
    print(ins[ins["series"] == "roll-adjusted"].round(3).to_string(index=False))
    oos = out_of_sample(p, y)
    oos.to_csv(res / "regime_out_of_sample.csv", index=False)
    (ROOT / "figures").mkdir(exist_ok=True)
    plot(ins, ROOT / "figures" / "regime_hedge_ratios.png")
    print("wrote results/regime_in_sample.csv, results/regime_out_of_sample.csv, figures/regime_hedge_ratios.png")


if __name__ == "__main__":
    main()
