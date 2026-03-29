"""Fuel metrics computed in Python (no Excel formulas)."""

from __future__ import annotations

from typing import Any, List

import numpy as np
import pandas as pd

from models import DailyEntry, SessionConstants

PURCHASING_PRICE_ADDEND = 0.0115

# Display / export order (Location omitted). Trailing columns are supporting inputs/metrics.
REPORT_COLUMN_ORDER: List[str] = [
    "Date",
    "Beginning Fuel Balance",
    "Usage (Gallons)",
    "Delivery (Gallons)",
    "Ending Fuel Balance",
    "Cost of Fuel on Hand",
    "Average Days of Fuel on Hand",
    "Fuel Revenue at Daily Selling Price",
    "Cost of Fuel per Gallon",
    "Daily Gain/Loss per Gallon",
    "Total Tank Ullage",
    "90% Tank Ullage",
    "Daily Variance",
    "Month to Date Variance",
    "Selling Price Per Gallon (Before Taxes & Fees)",
    "Purchasing Price Per Gallon",
    "MVI Total Fuel Taxes/fees ($/gal)",
    "Number of Tanks",
    "Purchasing Total Fuel Taxes/fees ($/gal)",
    "Tank Size (gal)",
    "Usage 10-Day Moving Average",
    "Current Fuel Cost ($/gal)",
    "Purchasing Price Base",
]


def _sorted_entries(entries: List[DailyEntry]) -> List[DailyEntry]:
    return sorted(entries, key=lambda e: e.entry_date)


def compute_report_dataframe(
    constants: SessionConstants,
    entries: List[DailyEntry],
) -> pd.DataFrame:
    """
    Build a full report table with inputs and calculated columns.

    Usage 10-day moving average uses only prior rows (excludes current day).
    Month-to-date variance resets at each calendar month boundary.
    """
    rows = _sorted_entries(entries)
    n = len(rows)
    if n == 0:
        return pd.DataFrame()

    usage = np.array([r.usage_gallons for r in rows], dtype=float)
    delivery = np.array([r.delivery_gallons for r in rows], dtype=float)
    daily_var = np.array([r.daily_variance for r in rows], dtype=float)
    selling = np.array([r.selling_price_per_gallon_before_taxes for r in rows], dtype=float)
    purch_base = np.array([r.purchasing_price_base for r in rows], dtype=float)

    dates = pd.to_datetime([r.entry_date for r in rows])

    # Usage MA: for index i, mean of usage[i-10 : i] (exclusive end at i)
    usage_ma = np.full(n, np.nan, dtype=float)
    for i in range(n):
        if i == 0:
            continue
        start = max(0, i - 10)
        usage_ma[i] = float(np.mean(usage[start:i]))

    beginning = np.zeros(n, dtype=float)
    beginning[0] = constants.starting_beginning_fuel_balance
    purch_price_pg = purch_base + PURCHASING_PRICE_ADDEND

    ending = np.zeros(n, dtype=float)
    ending[0] = (
        beginning[0]
        + delivery[0]
        - usage[0]
        + daily_var[0]
    )
    for i in range(1, n):
        beginning[i] = ending[i - 1]
        ending[i] = beginning[i] + delivery[i] - usage[i] + daily_var[i]

    tank_cap = constants.num_tanks * constants.tank_size_gallons
    cfc = constants.current_fuel_cost_per_gallon
    mvi = constants.mvi_total_fuel_taxes_per_gallon

    cost_on_hand = ending * cfc
    avg_days = np.where(
        np.isfinite(usage_ma) & (usage_ma > 0),
        ending / usage_ma,
        np.nan,
    )
    # PRD: Fuel Revenue = Ending × (Selling Price + MVI taxes/fees per gal)
    fuel_revenue = ending * (selling + mvi)
    cost_per_gal = np.where(ending != 0, cost_on_hand / ending, np.nan)
    gain_loss_pg = np.where(ending != 0, (fuel_revenue - cost_on_hand) / ending, np.nan)
    total_ullage = tank_cap - ending
    ullage_90 = tank_cap * 0.9 - ending

    df = pd.DataFrame(
        {
            "Date": dates,
            "Beginning Fuel Balance": beginning,
            "Usage (Gallons)": usage,
            "Delivery (Gallons)": delivery,
            "Ending Fuel Balance": ending,
            "Cost of Fuel on Hand": cost_on_hand,
            "Average Days of Fuel on Hand": avg_days,
            "Fuel Revenue at Daily Selling Price": fuel_revenue,
            "Cost of Fuel per Gallon": cost_per_gal,
            "Daily Gain/Loss per Gallon": gain_loss_pg,
            "Total Tank Ullage": total_ullage,
            "90% Tank Ullage": ullage_90,
            "Daily Variance": daily_var,
            "Selling Price Per Gallon (Before Taxes & Fees)": selling,
            "Purchasing Price Per Gallon": purch_price_pg,
            "MVI Total Fuel Taxes/fees ($/gal)": [mvi] * n,
            "Number of Tanks": [constants.num_tanks] * n,
            "Purchasing Total Fuel Taxes/fees ($/gal)": [
                constants.purchasing_total_fuel_taxes_per_gallon
            ]
            * n,
            "Tank Size (gal)": [constants.tank_size_gallons] * n,
            "Usage 10-Day Moving Average": usage_ma,
            "Current Fuel Cost ($/gal)": [cfc] * n,
            "Purchasing Price Base": purch_base,
        }
    )

    ym = df["Date"].dt.to_period("M")
    df["Month to Date Variance"] = df.groupby(ym, sort=False)["Daily Variance"].cumsum()

    return df[REPORT_COLUMN_ORDER]


def empty_report_message() -> str:
    return "No daily entries yet. Add a day after starting a session."
