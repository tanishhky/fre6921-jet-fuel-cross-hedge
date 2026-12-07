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
<!-- other members add their commands here -->

Hedge engine and baseline (Tanishk):
```bash
python -m src.hedge.interim_data     # builds data/processed/daily_prices.csv (interim, until the data pipeline lands)
python -m src.hedge.run_baseline     # results/baseline_*.csv and figures/baseline_rolling_h.png
pytest -q                            # includes the no-lookahead tests
```

Data pipeline and diagnostics (Tianze), in this order:
```bash
python -m src.data.build                     # data/processed/daily_prices.csv and curve.csv (raw downloads cached in data/raw/)
python -m src.diagnostics.basis              # basis and roll-gap tables, figures/basis.png
python -m src.diagnostics.convenience_yield  # data/processed/convenience_yield.csv, convenience yield and Working curve tables and figures
python -m src.diagnostics.post2013           # results/post2013.csv
pytest -q                                    # includes tests/test_data.py
```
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
