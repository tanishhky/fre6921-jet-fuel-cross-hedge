"""Final scenario run: tables and figures for 2008, 2020, 2022 and 2026. Owner: Rohit Kakumani.

Run:  python -m src.scenarios.run

Writes results/scenarios_by_quarter.csv, results/scenarios_by_year.csv,
figures/margin_paths.png and figures/fuel_bill.png.

Futures column: ho_adj (roll-adjusted) for 2008, 2020 and 2022. For 2026 the quoted front month ho is
used, because ho_adj ends in April 2024. The fourth quarter of 2026 runs to the sample end only.
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd

from src.config import GALLONS_PER_CONTRACT, ROOT, SCENARIO_YEARS, load_prices
from src.scenarios.engine import margin_path, quarter_dates, run_scenarios, write_csv

# Margin levels in dollars per contract for the front month, copied by hand from docs/margins.md.

# Initial margin stated by the source, one level used for the whole year.
INITIAL_PUBLISHED = {2008: 13_500.00, 2026: 12_216.60}

# CME minimum performance bond (HO-01) in force on each quarter's hedge date. The CME history file
# starts on 2020-09-30, so the first three quarters of 2020 have no published level.
MAINTENANCE_PUBLISHED = {
    (2020, 4): 4_500.00,    # 2020-09-30
    (2022, 1): 5_950.00,    # 2021-12-31
    (2022, 2): 17_000.00,   # 2022-03-31
    (2022, 3): 14_000.00,   # 2022-06-30
    (2022, 4): 12_250.00,   # 2022-09-30
}
INITIAL_OVER_MAINTENANCE = 1.10   # assumption: same ratio as the 2026 schedule (12,216.60 / 11,106)
REFERENCE_YEAR = 2026             # the year whose margin is turned into a percentage of contract value

HEDGED = ("one-to-one", "minimum variance")
COLORS = {"no hedge": "grey", "one-to-one": "tab:blue", "minimum variance": "tab:orange"}


def futures_column(prices, year):
    """ho_adj where it exists for the whole year, otherwise the quoted front month ho."""
    if year == 2026 or "ho_adj" not in prices.columns:
        return "ho"
    return "ho_adj"


def margin_share_of_contract_value(prices):
    """Reference-year initial margin as a share of the contract value on the last day of the sample."""
    last_price = prices["ho"].dropna().iloc[-1]               # quoted price level, $/gal
    contract_value = last_price * GALLONS_PER_CONTRACT        # dollars
    return INITIAL_PUBLISHED[REFERENCE_YEAR] / contract_value


def initial_margin_level(prices, year, quarter, hedge_date, share):
    """Initial margin in dollars per contract for one quarter, and how the level was obtained."""
    if year in INITIAL_PUBLISHED:
        return INITIAL_PUBLISHED[year], "published initial"
    if (year, quarter) in MAINTENANCE_PUBLISHED:
        level = INITIAL_OVER_MAINTENANCE * MAINTENANCE_PUBLISHED[(year, quarter)]
        return level, "1.10 x published maintenance"
    # no published level: same share of contract value as today, at the quoted price on the hedge date
    price = prices.loc[pd.Timestamp(hedge_date), "ho"]
    return share * price * GALLONS_PER_CONTRACT, "assumed share of contract value"


def add_initial_margin(table, prices):
    """Initial margin posted for the position in $ million, and where the per-contract level came from."""
    share = margin_share_of_contract_value(prices)
    levels = []
    basis = []
    for row in table.itertuples():
        level, how = initial_margin_level(prices, row.year, row.quarter, row.hedge_date, share)
        levels.append(round(level, 2))
        basis.append(how)
    table["initial_margin_usd_per_contract"] = levels
    table["initial_margin_basis"] = basis
    table["initial_margin_usd_million"] = (table["contracts"] * table["initial_margin_usd_per_contract"] / 1e6).round(2)
    return table


def by_year(quarters):
    """One row per year and strategy: the year's fuel bill and its largest quarterly cash needs."""
    groups = quarters.groupby(["year", "strategy", "futures_column"], sort=False)
    table = groups.agg(
        quarters=("quarter", "count"),
        mean_hedge_ratio=("hedge_ratio", "mean"),
        max_contracts=("contracts", "max"),
        fuel_bill_usd_million=("fuel_bill_usd_million", "sum"),
        worst_cash_call_usd_million=("worst_cash_call_usd_million", "max"),
        max_initial_margin_usd_million=("initial_margin_usd_million", "max"),
    ).reset_index()
    table["mean_hedge_ratio"] = table["mean_hedge_ratio"].round(4)
    table["fuel_bill_usd_million"] = table["fuel_bill_usd_million"].round(2)
    return table


def year_margin_path(prices, quarters, year, strategy):
    """Cumulative margin cash flow over the year in $ million, carried from one quarter to the next."""
    rows = quarters[(quarters["year"] == year) & (quarters["strategy"] == strategy)]
    pieces = []
    carried = 0.0
    for row in rows.itertuples():
        hedge_date, close_date = quarter_dates(prices, year, row.quarter, row.futures_column)
        held = prices.loc[hedge_date:close_date, row.futures_column].dropna()
        path, worst_call = margin_path(held, row.contracts)
        pieces.append(path + carried)
        carried = carried + path.iloc[-1]
    return pd.concat(pieces) / 1e6


def plot_margin_paths(prices, quarters, path):
    years = list(quarters["year"].unique())
    fig, axes = plt.subplots(2, 2, figsize=(11, 7))
    for ax, year in zip(axes.ravel(), years):
        for strategy in HEDGED:
            line = year_margin_path(prices, quarters, year, strategy)
            ax.plot(line.index, line.values, label=strategy, color=COLORS[strategy])
        fut = quarters.loc[quarters["year"] == year, "futures_column"].iloc[0]
        ax.axhline(0, color="black", linewidth=0.8)
        ax.set_title(f"{year} (futures column: {fut})")
        ax.set_ylabel("Cumulative margin cash flow ($ million)")
        ax.tick_params(axis="x", rotation=30)
        ax.grid(alpha=0.3)
    axes[0, 0].legend()
    fig.suptitle("Variation margin on the long HO hedge, 50 million gallons per quarter")
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150)
    plt.close(fig)


def plot_fuel_bill(years_table, path):
    years = list(years_table["year"].unique())
    strategies = ["no hedge", "one-to-one", "minimum variance"]
    width = 0.25
    fig, ax = plt.subplots(figsize=(9, 5))
    for i, strategy in enumerate(strategies):
        rows = years_table[years_table["strategy"] == strategy]
        x = [years.index(y) + (i - 1) * width for y in rows["year"]]
        ax.bar(x, rows["fuel_bill_usd_million"], width, label=strategy, color=COLORS[strategy])
    ax.set_xticks(range(len(years)))
    ax.set_xticklabels([str(y) for y in years])
    ax.set_ylabel("Fuel bill for the year ($ million)")
    ax.set_title("Yearly fuel bill, 50 million gallons per quarter (2026 Q4 runs to the sample end)")
    ax.legend()
    ax.grid(axis="y", alpha=0.3)
    fig.tight_layout()
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=150)
    plt.close(fig)


if __name__ == "__main__":
    prices = load_prices()
    if "ho_adj" not in prices.columns:
        print("NOTE: no ho_adj column in the price file, so every year uses ho. Rebuild with src.data.build.")

    tables = []
    for year in SCENARIO_YEARS:
        tables.append(run_scenarios(prices, [year], futures_column(prices, year)))
    quarters = add_initial_margin(pd.concat(tables, ignore_index=True), prices)
    years_table = by_year(quarters)

    write_csv(quarters, ROOT / "results" / "scenarios_by_quarter.csv")
    write_csv(years_table, ROOT / "results" / "scenarios_by_year.csv")
    plot_margin_paths(prices, quarters, ROOT / "figures" / "margin_paths.png")
    plot_fuel_bill(years_table, ROOT / "figures" / "fuel_bill.png")

    share = margin_share_of_contract_value(prices)
    print(f"assumed margin share of contract value for quarters with no published level: {share:.2%}")
    print(years_table.to_string(index=False))
    print("wrote results/scenarios_by_quarter.csv, results/scenarios_by_year.csv, "
          "figures/margin_paths.png, figures/fuel_bill.png")
