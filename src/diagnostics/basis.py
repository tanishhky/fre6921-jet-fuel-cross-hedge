"""Step 3: basis and roll diagnostics. Owner: Tianze Xia.

Writes results/basis_by_year.csv, results/basis_autocorrelation.csv, results/roll_gaps_by_year.csv
and figures/basis.png. Needs `python -m src.data.build` first.

Run:  python -m src.diagnostics.basis
"""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from src.config import ROOT, SCENARIO_YEARS, load_prices
from src.data.build import HO1, HO2, RAW, roll_flags

RESULTS = ROOT / "results"
FIGURES = ROOT / "figures"
LAGS = (1, 5, 21, 63)   # trading days


# ---------- loading (scaffold) ----------

def eia_contracts() -> pd.DataFrame:
    """EIA HO contracts 1 and 2 ($/gal) on the dates where both exist, from the data/raw cache."""
    f1, f2 = (pd.read_csv(RAW / f"{s}.csv", index_col=0, parse_dates=True).iloc[:, 0] for s in (HO1, HO2))
    c12 = pd.concat([f1, f2], axis=1, join="inner").dropna()
    c12.columns = ["f1", "f2"]
    return c12


# ---------- [I WRITE] ----------

def basis(daily):
    return daily["jet"] - daily["ho"]


def basis_by_year(b):
    stats = ["mean", "std", "min", "max"]
    table = b.groupby(b.index.year).agg(stats)
    table.loc["All"] = b.agg(stats)
    table.columns = ["mean ($/gal)", "std ($/gal)", "lowest ($/gal)", "highest ($/gal)"]
    table.index.name = "year"
    return table


def basis_autocorrelation(b, lags=LAGS):
    values = [b.autocorr(lag) for lag in lags]
    return pd.DataFrame({"autocorrelation": values}, index=pd.Index(lags, name="lag (trading days)"))


def roll_gaps_by_year(c12):
    roll = roll_flags(c12.index)
    gap = (c12["f2"].shift(1) - c12["f1"].shift(1))[roll]
    g = gap.groupby(gap.index.year)
    table = pd.DataFrame({
        "rolls": g.count(),
        "mean gap ($/gal)": g.mean(),
        "mean absolute gap ($/gal)": gap.abs().groupby(gap.index.year).mean(),
        "largest gap ($/gal)": g.agg(lambda x: x.loc[x.abs().idxmax()]),
    })
    table.index.name = "year"
    return table

# ---------- plot (scaffold) ----------

def plot_basis(b: pd.Series, path) -> None:
    fig, ax = plt.subplots(figsize=(10, 4))
    ax.plot(b.index, b.values, lw=0.6, color="tab:blue")
    for y in SCENARIO_YEARS:
        ax.axvspan(pd.Timestamp(y, 1, 1), pd.Timestamp(y, 12, 31), color="grey", alpha=0.2, lw=0)
    ax.axhline(0, color="black", lw=0.5)
    ax.set_title("Basis: Gulf Coast jet fuel spot minus NYMEX HO front month")
    ax.set_xlabel("Date (shaded: " + ", ".join(map(str, SCENARIO_YEARS)) + ")")
    ax.set_ylabel("Basis ($/gal)")
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150)
    plt.close(fig)


# ---------- run (scaffold) ----------

def main() -> None:
    daily = load_prices()
    b = basis(daily)
    tables = {
        "basis_by_year.csv": basis_by_year(b),
        "basis_autocorrelation.csv": basis_autocorrelation(b),
        "roll_gaps_by_year.csv": roll_gaps_by_year(eia_contracts()),
    }
    RESULTS.mkdir(parents=True, exist_ok=True)
    for name, df in tables.items():
        df.to_csv(RESULTS / name)
        print(f"wrote results/{name} : {len(df)} rows")
    plot_basis(b, FIGURES / "basis.png")
    print("wrote figures/basis.png")

    print(f"check: mean {b.mean():.4f} (-0.0488), std {b.std():.4f} (0.1237), "
          f"lag-1 autocorrelation {b.autocorr(1):.3f} (0.951), "
          f"highest {b.max():.3f} on {b.idxmax().date()} (1.875 on 2008-09-12)")


if __name__ == "__main__":
    main()
