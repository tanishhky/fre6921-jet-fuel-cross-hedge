"""Hedge effectiveness on the cleaned data: quoted front month vs roll-adjusted vs roll days dropped.
Owner: Tanishk Yadav.

All three versions use the same days, 1994-02-08 to 2024-04-05, which is where ho_adj exists, so the only
thing that differs between them is how the futures roll is treated:

  quoted             ho as EIA publishes it, which jumps when the front contract rolls
  roll-adjusted      ho_adj, the contract a hedger actually holds, with the roll gaps taken out
  roll days dropped  ho and jet with each roll day's move left out of both series

The numbers move a lot with the day the count of non-overlapping changes starts from (in sample, the
quarterly R squared on the quoted series runs from about 0.70 to 0.98), so every figure is averaged over
all possible start days: 5 for a week, 21 for a month, 63 for a quarter. The lowest and highest values
across start days sit next to the average. The 95% bootstrap intervals are for the first start day, which
is the same decision grid the baseline uses.

Writes results/effectiveness_in_sample.csv, results/effectiveness_out_of_sample.csv and
figures/effectiveness.png. Needs python -m src.data.build first.

Run:  python -m src.hedge.run_effectiveness
"""
from __future__ import annotations

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from src.config import HORIZONS, ROOT, WINDOWS, load_prices

from .engine import changes, estimate_hedge_ratio, hedge_effectiveness
from .rolling import rolling_out_of_sample, summarize

# futures column and the matching spot column for each way of treating the roll
SERIES = {"quoted": ("jet", "ho"), "roll-adjusted": ("jet", "ho_adj"), "roll days dropped": ("jet_ex", "ho_ex")}
COLORS = {"quoted": "#257de0", "roll-adjusted": "#f47230", "roll days dropped": "#00b894"}


def common_span(px: pd.DataFrame) -> pd.DataFrame:
    """The rows where ho_adj exists, plus jet and ho with the roll day's change taken out of both."""
    p = px.loc[px["ho_adj"].first_valid_index():px["ho_adj"].last_valid_index()].copy()
    roll = p["roll_day"].astype(bool)
    for col in ("jet", "ho"):
        # a running total of the daily changes, skipping roll days; uses only past rows
        p[f"{col}_ex"] = p[col].iloc[0] + p[col].diff().where(~roll, 0.0).fillna(0.0).cumsum()
    return p


def low_mean_high(values) -> tuple[float, float, float]:
    v = np.asarray(values, float)
    return float(v.min()), float(v.mean()), float(v.max())


def in_sample(p: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for name, hz in HORIZONS.items():
        for label, (s, f) in SERIES.items():
            # start day k: the last change ends k trading days before the end of the span
            ends = [p.index[-1 - k] for k in range(hz)]
            fits = [estimate_hedge_ratio(p, d, hz, spot=s, fut=f) for d in ends]
            naive = []
            for d in ends:
                ch = changes(p, hz, d, s, f)
                naive.append(hedge_effectiveness(ch["dS"], ch["dF"], 1.0))
            h, r2, he1 = (low_mean_high(x) for x in ([q.h for q in fits], [q.r2 for q in fits], naive))
            rows.append({"horizon": name, "series": label, "start days": hz, "changes": fits[0].n,
                         "h* mean": h[1], "h* low": h[0], "h* high": h[2],
                         "HE of h* mean": r2[1], "HE of h* low": r2[0], "HE of h* high": r2[2],
                         "HE of 1:1 mean": he1[1], "HE of 1:1 low": he1[0], "HE of 1:1 high": he1[2]})
    return pd.DataFrame(rows)


def out_of_sample(p: pd.DataFrame) -> pd.DataFrame:
    rows = []
    for name, hz in HORIZONS.items():
        for wname, wdays in WINDOWS.items():
            window = wdays // hz
            for label, (s, f) in SERIES.items():
                runs = [rolling_out_of_sample(p, hz, window, spot=s, fut=f, offset=k) for k in range(hz)]
                naive = low_mean_high([hedge_effectiveness(o["dS"], o["dF"], 1.0) for o in runs])
                mv = low_mean_high([hedge_effectiveness(o["dS"], o["dF"], o["h_mv"]) for o in runs])
                first = summarize(runs[0])
                rows.append({"horizon": name, "window": wname, "series": label, "start days": hz,
                             "decisions (first start day)": first["n"], "first decision": first["first"],
                             "last realised": first["last"],
                             "HE of 1:1 mean": naive[1], "HE of 1:1 low": naive[0], "HE of 1:1 high": naive[2],
                             "HE of 1:1 CI low": first["he_naive_ci"][0], "HE of 1:1 CI high": first["he_naive_ci"][1],
                             "HE of h* mean": mv[1], "HE of h* low": mv[0], "HE of h* high": mv[2],
                             "HE of h* CI low": first["he_mv_ci"][0], "HE of h* CI high": first["he_mv_ci"][1],
                             "h* mean (first start day)": first["h_mean"], "h* lowest": first["h_min"],
                             "h* highest": first["h_max"]})
                print(f"{name:9s} {wname:8s} {label:17s} 1:1 {naive[1]:.3f}  h* {mv[1]:.3f}")
    return pd.DataFrame(rows)


def plot(oos: pd.DataFrame, path) -> None:
    """Out-of-sample share of variance removed, ten-year window, average over start days with the range."""
    t = oos[oos["window"] == "10 years"]
    fig, axes = plt.subplots(1, 2, figsize=(9.5, 4.2), sharey=True)
    for ax, (key, title) in zip(axes, [("HE of 1:1", "one-to-one hedge"), ("HE of h*", "minimum-variance hedge")]):
        for j, label in enumerate(SERIES):
            r = t[t["series"] == label]
            x = np.arange(len(r)) + (j - 1) * 0.22
            ax.vlines(x, 100 * r[f"{key} low"], 100 * r[f"{key} high"], color=COLORS[label], lw=2)
            ax.plot(x, 100 * r[f"{key} mean"], "o", ms=8, color=COLORS[label], label=label,
                    markeredgecolor="white", markeredgewidth=1.5)
        ax.set_xticks(range(len(HORIZONS)), list(HORIZONS))
        ax.set_title(title, fontsize=10, color="#191919")
        ax.grid(axis="y", color="#e6e6e6", lw=0.8)
        ax.set_axisbelow(True)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
        ax.tick_params(colors="#666666")
    axes[0].set_ylabel("variance removed out of sample (%)", color="#666666")
    axes[0].legend(frameon=False, fontsize=9, loc="lower left")
    fig.suptitle("Jet fuel hedged with NYMEX HO, rolling ten-year window, 1994 to 2024: "
                 "dot = average over start days, line = range", fontsize=10, color="#191919")
    fig.tight_layout()
    fig.savefig(path, dpi=200)


def main() -> None:
    p = common_span(load_prices())
    print(f"sample {p.index[0].date()} to {p.index[-1].date()}, {len(p)} days")
    res = ROOT / "results"
    res.mkdir(exist_ok=True)
    ins = in_sample(p)
    ins.to_csv(res / "effectiveness_in_sample.csv", index=False)
    print(ins[["horizon", "series", "h* mean", "HE of h* mean", "HE of 1:1 mean"]].round(3).to_string(index=False))
    oos = out_of_sample(p)
    oos.to_csv(res / "effectiveness_out_of_sample.csv", index=False)
    (ROOT / "figures").mkdir(exist_ok=True)
    plot(oos, ROOT / "figures" / "effectiveness.png")
    print("wrote results/effectiveness_in_sample.csv, results/effectiveness_out_of_sample.csv, figures/effectiveness.png")


if __name__ == "__main__":
    main()
