# FRE-GY 6921 Term Group Project: Group 3

Cross-hedging U.S. Gulf Coast jet fuel with NY Harbor ULSD (HO) futures.

Members: Tanishk Yadav (ty2766), Tianze Xia (tx717), Rohit Kakumani (vk2851)

Instructor: Bruno G. Kamdem, Ph.D. | NYU Tandon, Department of Finance and Risk Engineering

## Overview
<!-- one paragraph, written by the group -->

## Setup
Python 3.12 or newer.

```bash
git clone https://github.com/tanishhky/fre6921-jet-fuel-cross-hedge.git
cd fre6921-jet-fuel-cross-hedge
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

## Data access
All data are public and are downloaded by running python -m src.data.build (prices and the T-bill rate) and python -m src.diagnostics.convenience_yield (the weekly inventory series), which save the raw files to data/raw/; the data used here were retrieved on December 6, 2026. Daily jet fuel spot prices and the NYMEX heating oil (NY Harbor ULSD) futures prices for contracts 1, 2 and 4 come from the U.S. Energy Information Administration (EIA), as do the weekly distillate fuel oil stocks and product supplied used for the days-of-supply measure. The 3-month Treasury bill rate comes from FRED. EIA's futures series end on April 5, 2024, so after that date the front-month heating oil price is taken from Yahoo Finance (HO=F), and the ho_source column records which source each row uses. Because the second contract is only available from EIA, the roll-adjusted series ho_adj and the futures curve stop on April 5, 2024.

## How to run
Everything runs from the repository root, in this order. Each step reads what the steps before it wrote.
```bash
python -m src.data.build                     # data/processed/daily_prices.csv and curve.csv (raw downloads cached in data/raw/)
python -m src.hedge.run_baseline             # results/baseline_*.csv and figures/baseline_rolling_h.png
python -m src.diagnostics.basis              # basis and roll-gap tables, figures/basis.png
python -m src.diagnostics.convenience_yield  # data/processed/convenience_yield.csv, convenience yield and Working curve tables and figures
python -m src.diagnostics.post2013           # results/post2013.csv
python -m src.hedge.run_effectiveness        # hedge effectiveness: quoted vs roll-adjusted vs roll days dropped (about 30 s)
python -m src.hedge.run_regimes              # hedge ratios by convenience-yield regime (about 20 s)
pytest -q                                    # data tests, engine tests and the no-lookahead tests
```

Scenarios, Excel cross-check and demo (Rohit), after the steps above:
```bash
python -m src.scenarios.run                  # results/scenarios_by_*.csv, figures/margin_paths.png and fuel_bill.png
python -m src.scenarios.excel_export         # excel/hedge_ratio_check_prices.csv and hedge_ratio_check.xlsx
jupyter notebook notebooks/demo.ipynb        # live demo: run all cells, change an input in cell 2, rerun (about 20 s)
```
Margin levels and their sources are in `docs/margins.md`.

`src/hedge/interim_data.py` was the stopgap data build used for the revised proposal. `src/data/build.py` replaces it and only borrows its download helpers, so don't run it on its own: it would overwrite daily_prices.csv without ho_adj.
Delete `data/raw/` to download fresh data; the sample is cut at `SAMPLE_END` in `src/config.py`.

## Repository layout
- `src/` Python code
- `data/` downloaded data (not committed, see `.gitignore`)
- `notebooks/` analysis and live demo
- `tests/` tests (run with `pytest`)
- `excel/` Excel cross-check workbook
- `docs/` proposals and report PDFs
- `figures/` generated figures
- `TODO.md` task list and owners

## Results
<!-- tables and figures mapped to the code that produced them -->

| Output | Content (units) | Code | Owner |
|---|---|---|---|
| `data/processed/daily_prices.csv` | jet, ho, ho_adj, roll_gap ($/gal); ho_source, roll_day, post2013 | `src/data/build.py` | Tianze |
| `data/processed/curve.csv` | HO contracts 1, 2, 4 ($/gal); 13-week bill (percent, discount basis) | `src/data/build.py` | Tianze |
| `results/basis_by_year.csv` | basis mean, std, lowest, highest by year and full sample ($/gal) | `src/diagnostics/basis.py` | Tianze |
| `results/basis_autocorrelation.csv` | basis autocorrelation at lags 1, 5, 21, 63 (trading days) | `src/diagnostics/basis.py` | Tianze |
| `results/roll_gaps_by_year.csv` | rolls per year; mean, mean absolute and largest roll gap ($/gal) | `src/diagnostics/basis.py` | Tianze |
| `figures/basis.png` | basis over time, 2008, 2020, 2022 and 2026 shaded ($/gal) | `src/diagnostics/basis.py` | Tianze |
| `data/processed/convenience_yield.csv` | implied convenience yield at u = 0 (per year) | `src/diagnostics/convenience_yield.py` | Tianze |
| `results/convenience_yield_summary.csv` | convenience yield mean, std, lowest, highest for u = 0, 5%, 10% (per year) | `src/diagnostics/convenience_yield.py` | Tianze |
| `figures/convenience_yield.png` | convenience yield over time, u = 0 (per year) | `src/diagnostics/convenience_yield.py` | Tianze |
| `results/working_curve.csv` | Working-curve fit a, b, c, R squared, number of weeks | `src/diagnostics/convenience_yield.py` | Tianze |
| `figures/working_curve.png` | convenience yield (per year) vs. distillate days of supply (days) | `src/diagnostics/convenience_yield.py` | Tianze |
| `results/post2013.csv` | post-2013 hedge ratio h (gal HO per gal jet), s.e., R squared by horizon | `src/diagnostics/post2013.py` | Tianze |
| `results/baseline_in_sample.csv` | in-sample h* (gal HO per gal jet), s.e., R squared, quoted front month, 1990 to 2026 | `src/hedge/run_baseline.py` | Tanishk |
| `results/baseline_out_of_sample.csv` | out-of-sample share of variance removed by 1:1 and h*, 10- and 3-year windows, 95% bootstrap intervals | `src/hedge/run_baseline.py` | Tanishk |
| `figures/baseline_rolling_h.png` | rolling ten-year h* on decision dates (gal HO per gal jet) | `src/hedge/run_baseline.py` | Tanishk |
| `results/effectiveness_in_sample.csv` | in-sample h* and share of variance removed by h* and by 1:1, quoted vs roll-adjusted vs roll days dropped, 1994 to 2024; average, low and high over start days | `src/hedge/run_effectiveness.py` | Tanishk |
| `results/effectiveness_out_of_sample.csv` | out-of-sample share of variance removed by 1:1 and h*, same three series, 10- and 3-year windows; average, low and high over start days; 95% bootstrap intervals | `src/hedge/run_effectiveness.py` | Tanishk |
| `figures/effectiveness.png` | out-of-sample variance removed (%), ten-year window, the three series side by side | `src/hedge/run_effectiveness.py` | Tanishk |
| `results/regime_in_sample.csv` | h*, s.e., R squared in the low, middle and high third of the convenience yield, 1994 to 2024 (descriptive) | `src/hedge/run_regimes.py` | Tanishk |
| `results/regime_out_of_sample.csv` | out-of-sample variance removed by 1:1, static h* and regime h*, ten-year window; regime minus static with 95% bootstrap interval | `src/hedge/run_regimes.py` | Tanishk |
| `figures/regime_hedge_ratios.png` | h* by third of the convenience yield, roll-adjusted HO, two standard errors (gal HO per gal jet) | `src/hedge/run_regimes.py` | Tanishk |
| `results/scenarios_by_quarter.csv` | hedge ratio, contracts, fuel bill and worst cash call ($ million) by quarter for no hedge, 1:1 and h*; initial margin ($ per contract and $ million) and its basis; 2008, 2020, 2022 on ho_adj, 2026 on ho | `src/scenarios/run.py`, `src/scenarios/engine.py` | Rohit |
| `results/scenarios_by_year.csv` | yearly fuel bill, largest quarterly worst cash call and largest initial margin ($ million) for the three strategies | `src/scenarios/run.py` | Rohit |
| `figures/margin_paths.png` | cumulative variation margin cash flow on the long HO hedge, one panel per year ($ million) | `src/scenarios/run.py` | Rohit |
| `figures/fuel_bill.png` | yearly fuel bill under the three strategies ($ million); 2026 Q4 runs to December 1 | `src/scenarios/run.py` | Rohit |
| `excel/hedge_ratio_check.xlsx` | one window (decision 2025-12-31, 21-day changes, n = 120) recomputed with Excel SLOPE, LINEST and RSQ next to the Python h, s.e. and R squared | `src/scenarios/excel_export.py` | Rohit |
| `docs/margins.md` | HO initial and maintenance margin levels ($ per contract), sources, retrieval dates and assumptions | manual record, no script | Rohit |
