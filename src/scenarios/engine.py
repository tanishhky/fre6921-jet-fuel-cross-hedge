"""Scenario engine: quarterly fuel bill and margin cash for the three strategies. Owner: Rohit Kakumani.

The carrier buys GALLONS_PER_QUARTER gallons at the spot price on the last trading day of each quarter.
The hedge is set on the last trading day before the quarter and closed on the quarter's last trading day.
"""
import pandas as pd

from src.config import GALLONS_PER_CONTRACT, GALLONS_PER_QUARTER, HORIZONS
from src.hedge import estimate_hedge_ratio

WINDOW = 40   # quarterly changes in the 10-year estimation window


def contracts(h):
    """Number of HO contracts (whole contracts) for hedge ratio h."""
    gallons_hedged = h * GALLONS_PER_QUARTER
    return int(round(gallons_hedged / GALLONS_PER_CONTRACT))


def fuel_bill(S_end, F_start, F_end, N):
    """Net fuel bill for the quarter in dollars: spot purchase minus the futures gain."""
    spot_cost = GALLONS_PER_QUARTER * S_end
    futures_gain = N * GALLONS_PER_CONTRACT * (F_end - F_start)   # long futures gain when F rises
    return spot_cost - futures_gain


def margin_path(F, N):
    """Cumulative variation margin cash flow in dollars, and the worst cash call in dollars.

    F is the futures price ($/gal) on each trading day from the hedge date to the close date.
    """
    daily_change = F.diff().dropna()                      # $/gal, first day has no change
    daily_cash = N * GALLONS_PER_CONTRACT * daily_change  # dollars received (+) or paid (-) each day
    path = daily_cash.cumsum()
    lowest = path.min() if len(path) else 0.0
    worst_call = max(0.0, -lowest)                        # zero if the path never goes negative
    return path, worst_call


def quarter_dates(prices, year, quarter, fut):
    """Hedge date (last trading day before the quarter) and close date (last trading day in it)."""
    days = prices[["jet", fut]].dropna().index
    q_start = pd.Timestamp(year=year, month=3 * (quarter - 1) + 1, day=1)
    q_end = q_start + pd.offsets.QuarterEnd(0)
    hedge_date = days[days < q_start][-1]
    close_date = days[(days >= q_start) & (days <= q_end)][-1]
    return hedge_date, close_date


def scenario_quarter(prices, year, quarter, fut):
    """Three rows (no hedge, one-to-one, minimum variance) for one quarter."""
    hedge_date, close_date = quarter_dates(prices, year, quarter, fut)
    # the hedge ratio uses only rows on or before the hedge date
    fit = estimate_hedge_ratio(prices, as_of=hedge_date, horizon=HORIZONS["1 quarter"], window=WINDOW, fut=fut)
    held = prices.loc[hedge_date:close_date, fut].dropna()
    S_end = prices.loc[close_date, "jet"]
    F_start = held.iloc[0]
    F_end = held.iloc[-1]

    rows = []
    for strategy, h in (("no hedge", 0.0), ("one-to-one", 1.0), ("minimum variance", fit.h)):
        N = contracts(h)
        bill = fuel_bill(S_end, F_start, F_end, N)
        path, worst_call = margin_path(held, N)
        rows.append({
            "year": year,
            "quarter": quarter,
            "hedge_date": hedge_date.date(),
            "close_date": close_date.date(),
            "futures_column": fut,
            "strategy": strategy,
            "hedge_ratio": round(h, 4),
            "contracts": N,
            "fuel_bill_usd_million": round(bill / 1e6, 2),
            "worst_cash_call_usd_million": round(worst_call / 1e6, 2),
        })
    return rows


def run_scenarios(prices, years, fut):
    """Loop over years and quarters. Quarters with no trading days in the sample are skipped."""
    rows = []
    for year in years:
        for quarter in (1, 2, 3, 4):
            try:
                rows.extend(scenario_quarter(prices, year, quarter, fut))
            except IndexError:
                continue
    return pd.DataFrame(rows)


def write_csv(table, path):
    """Write a results table, creating the folder if needed."""
    path.parent.mkdir(parents=True, exist_ok=True)
    table.to_csv(path, index=False)
