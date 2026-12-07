"""Excel cross-check of one estimation window. Owner: Rohit Kakumani.

Decision date 2025-12-31, one-month horizon (21 trading days), 120 changes, so 121 price rows, column ho.
Writes the price rows to a CSV and builds excel/hedge_ratio_check.xlsx, where Excel recomputes the hedge
ratio with live formulas (SLOPE, LINEST, RSQ) next to the Python values.

Run:  python -m src.scenarios.excel_export
"""
import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Font

from src.config import ROOT, load_prices
from src.hedge import estimate_hedge_ratio, visible

DECISION = pd.Timestamp("2025-12-31")
HORIZON = 21
N_CHANGES = 120
CSV_OUT = ROOT / "excel" / "hedge_ratio_check_prices.csv"
XLSX_OUT = ROOT / "excel" / "hedge_ratio_check.xlsx"


def price_rows(prices):
    """Every 21st trading day counted back from the decision date, oldest first."""
    past = visible(prices, DECISION)[["jet", "ho"]].dropna()
    return past.iloc[::-HORIZON].iloc[:N_CHANGES + 1].iloc[::-1]


def build_workbook(rows, fit, path):
    wb = Workbook()

    # sheet 1: the prices and the changes, computed by Excel
    ws = wb.active
    ws.title = "prices"
    ws.append(["date", "jet spot ($/gal)", "HO front month ($/gal)",
               "dS: change in jet ($/gal)", "dF: change in HO ($/gal)"])
    for date, row in rows.iterrows():
        ws.append([date.date(), float(row["jet"]), float(row["ho"])])
    first = 2                      # first price row
    last = first + len(rows) - 1   # last price row
    for r in range(first + 1, last + 1):
        ws.cell(row=r, column=4, value=f"=B{r}-B{r - 1}")
        ws.cell(row=r, column=5, value=f"=C{r}-C{r - 1}")

    dS = f"prices!$D${first + 1}:$D${last}"
    dF = f"prices!$E${first + 1}:$E${last}"

    # sheet 2: Excel formulas next to the Python values
    ck = wb.create_sheet("check")
    ck.append(["quantity", "Excel (live formula)", "Python (src.hedge)", "difference (Excel - Python)"])
    ck.append(["hedge ratio h (dimensionless)", f"=SLOPE({dS},{dF})", fit.h])
    ck.append(["standard error of h", f"=INDEX(LINEST({dS},{dF},TRUE,TRUE),2,1)", fit.se])
    ck.append(["R squared", f"=RSQ({dS},{dF})", fit.r2])
    ck.append(["n (number of changes)", f"=COUNT({dF})", fit.n])
    for r in range(2, 6):
        ck.cell(row=r, column=4, value=f"=B{r}-C{r}")
        for c in (2, 3):
            ck.cell(row=r, column=c).number_format = "0.000000" if r < 5 else "0"
        ck.cell(row=r, column=4).number_format = "0.00E+00"
    ck.append([])
    ck.append([f"Decision date {DECISION.date()}, {HORIZON} trading days per change, column ho, "
               f"prices from {rows.index[0].date()} to {rows.index[-1].date()}."])

    for sheet in (ws, ck):
        for cell in sheet[1]:
            cell.font = Font(bold=True)
        for col in "ABCDE":
            sheet.column_dimensions[col].width = 30
    wb.save(path)


if __name__ == "__main__":
    prices = load_prices()
    rows = price_rows(prices)
    fit = estimate_hedge_ratio(prices, DECISION, horizon=HORIZON, window=N_CHANGES, fut="ho")

    CSV_OUT.parent.mkdir(parents=True, exist_ok=True)
    rows.rename(columns={"jet": "jet_usd_per_gal", "ho": "ho_usd_per_gal"}).to_csv(CSV_OUT)
    build_workbook(rows, fit, XLSX_OUT)

    print(f"wrote {CSV_OUT.name} and {XLSX_OUT.name}: {len(rows)} rows, "
          f"{rows.index[0].date()} to {rows.index[-1].date()}")
    print(f"Python values: h = {fit.h:.6f}, standard error = {fit.se:.6f}, R squared = {fit.r2:.6f}, n = {fit.n}")
