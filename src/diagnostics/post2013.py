"""Step 5: minimum-variance hedge ratio on the post-2013 (ULSD) sample. Owner: Tianze Xia.

Uses Tanishk's estimate_hedge_ratio on the rows with post2013 True, on the quoted front month `ho`,
in sample (all changes up to the last date), for the three horizons in src.config.

Writes results/post2013.csv. Needs `python -m src.data.build` first.

Run:  python -m src.diagnostics.post2013
"""
from __future__ import annotations

import pandas as pd

from src.config import HORIZONS, ROOT, load_prices
from src.hedge import estimate_hedge_ratio

RESULTS = ROOT / "results"


# ---------- post-2013 hedge ratios ----------

def post2013_hedge_ratios(daily: pd.DataFrame) -> pd.DataFrame:
    p = daily[daily["post2013"]]
    rows = {}
    for name, days in HORIZONS.items():
        fit = estimate_hedge_ratio(p, p.index[-1], days)
        rows[name] = {"trading days": days, "h (gal HO per gal jet)": fit.h, "s.e.": fit.se,
                      "hedge effectiveness (R squared)": fit.r2, "changes": fit.n,
                      "first change end": fit.first_change_end.date(),
                      "last change end": fit.last_change_end.date()}
    table = pd.DataFrame(rows).T
    table.index.name = "horizon"
    return table


# ---------- run ----------

def main() -> None:
    table = post2013_hedge_ratios(load_prices())
    RESULTS.mkdir(parents=True, exist_ok=True)
    table.to_csv(RESULTS / "post2013.csv")
    print("wrote results/post2013.csv")
    print(table.to_string())
    print("check: h = 0.966 (1 week), 1.022 (1 month), 1.012 (1 quarter)")


if __name__ == "__main__":
    main()
