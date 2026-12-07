"""Step 4: implied convenience yield from the HO curve, and the Working curve. Owner: Tianze Xia.

    y = r + u - ln(F4 / F1) / (T4 - T1)        (per year)

Writes data/processed/convenience_yield.csv (date, y at u = 0; Tanishk reads this),
results/convenience_yield_summary.csv, results/working_curve.csv,
figures/convenience_yield.png and figures/working_curve.png. Needs `python -m src.data.build` first.

Run:  python -m src.diagnostics.convenience_yield
"""
from __future__ import annotations

import io
import urllib.request

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.optimize import curve_fit

from src.config import ROOT, SCENARIO_YEARS
from src.data.build import CURVE, cached

RESULTS = ROOT / "results"
FIGURES = ROOT / "figures"
CY_OUT = ROOT / "data" / "processed" / "convenience_yield.csv"

EIA_WEEKLY = "https://www.eia.gov/dnav/pet/hist_xls/{}w.xls"
STOCKS = "WDISTUS1"      # U.S. distillate stocks, thousand barrels, week ending Friday
SUPPLIED = "WDIUPUS2"    # U.S. distillate product supplied, thousand barrels per day, week ending Friday
STORAGE = (0.0, 0.05, 0.10)   # u, storage cost per year as a fraction of price


# ---------- loading (scaffold) ----------

def eia_weekly(sid: str) -> pd.Series:
    req = urllib.request.Request(EIA_WEEKLY.format(sid), headers={"User-Agent": "Mozilla/5.0"})
    raw = urllib.request.urlopen(req, timeout=60).read()
    df = pd.read_excel(io.BytesIO(raw), sheet_name="Data 1", skiprows=2)
    df.columns = ["date", "value"]
    return df.dropna().set_index("date")["value"].astype(float)


def load_curve() -> pd.DataFrame:
    """date, f1, f2, f4 ($/gal), tbill (13-week bill, percent, discount basis)."""
    return pd.read_csv(CURVE, index_col="date", parse_dates=True)


# ---------- [I WRITE] ----------

def expiry_dates(date):
    t1 = date + pd.offsets.BMonthEnd(0)
    t4 = t1 + pd.offsets.BMonthEnd(3)
    return t1, t4


def continuous_bill_rate(d):
    return -np.log(1 - d * 91 / 360) * 365 / 91


def convenience_yield(f1, f4, r, u, t1, t4):
    tau = (t4 - t1).dt.days / 365
    return r + u - np.log(f4 / f1) / tau


def days_of_supply(stocks, supplied):
    avg = supplied.rolling(4).mean()
    I = (stocks / avg).dropna()
    I.index = I.index + pd.Timedelta(days=5)
    return I

def working_curve(I, a, b, c):
    """The Working curve: y = a + b * exp(-I / c)."""
    return a + b * np.exp(-I / c)


def fit_working_curve(I, y):
    (a, b, c), _ = curve_fit(working_curve, I, y, p0=[y.min(), 1.0, 10.0], maxfev=20000)
    resid = y - working_curve(I, a, b, c)
    r2 = 1 - (resid ** 2).sum() / ((y - y.mean()) ** 2).sum()
    return {"a": a, "b": b, "c": c, "R squared": r2, "number of weeks": len(y)}


# ---------- plots (scaffold) ----------

def plot_yield(y: pd.Series, path) -> None:
    fig, ax = plt.subplots(figsize=(10, 4))
    ax.plot(y.index, y.values, lw=0.6, color="tab:blue")
    for yr in SCENARIO_YEARS:
        ax.axvspan(pd.Timestamp(yr, 1, 1), pd.Timestamp(yr, 12, 31), color="grey", alpha=0.2, lw=0)
    ax.axhline(0, color="black", lw=0.5)
    ax.set_title("Implied convenience yield from NYMEX HO contracts 1 and 4 (u = 0)")
    ax.set_xlabel("Date (shaded: " + ", ".join(map(str, SCENARIO_YEARS)) + ")")
    ax.set_ylabel("Convenience yield (per year)")
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150)
    plt.close(fig)


def plot_working_curve(I: pd.Series, y: pd.Series, fit: dict, path) -> None:
    fig, ax = plt.subplots(figsize=(7, 5))
    ax.scatter(I, y, s=4, alpha=0.4, color="tab:blue", label="weekly observations")
    grid = np.linspace(I.min(), I.max(), 200)
    ax.plot(grid, working_curve(grid, fit["a"], fit["b"], fit["c"]), color="tab:red",
            label=f"fit, R squared = {fit['R squared']:.2f}")
    ax.set_title("Working curve: convenience yield vs. distillate days of supply")
    ax.set_xlabel("U.S. distillate days of supply (days)")
    ax.set_ylabel("Convenience yield (per year)")
    ax.legend()
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150)
    plt.close(fig)


# ---------- run (scaffold) ----------

def main() -> None:
    cv = load_curve()
    t = pd.DataFrame([expiry_dates(d) for d in cv.index], index=cv.index, columns=["t1", "t4"])
    r = continuous_bill_rate(cv["tbill"] / 100)

    ys = {u: convenience_yield(cv["f1"], cv["f4"], r, u, t["t1"], t["t4"]) for u in STORAGE}
    y0 = ys[0.0].rename("y")

    CY_OUT.parent.mkdir(parents=True, exist_ok=True)
    y0.to_frame().to_csv(CY_OUT, index_label="date")
    print(f"wrote data/processed/convenience_yield.csv : {len(y0)} days")

    summary = pd.DataFrame({u: {"mean (per year)": s.mean(), "std (per year)": s.std(),
                                "lowest (per year)": s.min(), "highest (per year)": s.max()}
                            for u, s in ys.items()}).T
    summary.index.name = "u (per year)"
    RESULTS.mkdir(parents=True, exist_ok=True)
    summary.to_csv(RESULTS / "convenience_yield_summary.csv")
    print("wrote results/convenience_yield_summary.csv")
    plot_yield(y0, FIGURES / "convenience_yield.png")
    print("wrote figures/convenience_yield.png")

    # Working curve: pair each weekly days-of-supply value with y on its publication date
    # (or the last trading day before it), so nothing is used before EIA published it.
    stocks = cached(STOCKS, lambda: eia_weekly(STOCKS))
    supplied = cached(SUPPLIED, lambda: eia_weekly(SUPPLIED))
    I = days_of_supply(stocks, supplied).dropna().rename("I").sort_index()
    I = I.loc[y0.index.min():y0.index.max()]
    pairs = pd.merge_asof(I.to_frame(), y0.to_frame(), left_index=True, right_index=True,
                          direction="backward").dropna()
    fit = fit_working_curve(pairs["I"], pairs["y"])
    pd.DataFrame([fit]).to_csv(RESULTS / "working_curve.csv", index=False)
    print("wrote results/working_curve.csv")
    plot_working_curve(pairs["I"], pairs["y"], fit, FIGURES / "working_curve.png")
    print("wrote figures/working_curve.png")

    d = pd.Timestamp("2024-04-05")
    print(f"check 2024-04-05: T1 {t.at[d, 't1'].date()} (2024-04-30), T4 {t.at[d, 't4'].date()} (2024-07-31), "
          f"r {r.at[d]:.5f} (0.05338), y {y0.at[d]:.4f} (0.0908)")
    print(f"check: average days of supply {I.mean():.1f} (about 34.5); fit {fit}")


if __name__ == "__main__":
    main()
