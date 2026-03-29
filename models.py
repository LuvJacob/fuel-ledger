"""Data structures for airport fuel reporting sessions."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any, List


@dataclass
class SessionConstants:
    """Values entered once when starting a reporting session."""

    location: str
    mvi_total_fuel_taxes_per_gallon: float
    num_tanks: int
    purchasing_total_fuel_taxes_per_gallon: float
    tank_size_gallons: float
    start_date: date
    starting_beginning_fuel_balance: float
    current_fuel_cost_per_gallon: float


@dataclass
class DailyEntry:
    """One day of user-entered fuel data."""

    entry_date: date
    usage_gallons: float
    delivery_gallons: float
    daily_variance: float
    selling_price_per_gallon_before_taxes: float
    purchasing_price_base: float


def constants_to_dict(c: SessionConstants) -> dict[str, Any]:
    return {
        "location": c.location,
        "mvi_total_fuel_taxes_per_gallon": c.mvi_total_fuel_taxes_per_gallon,
        "num_tanks": c.num_tanks,
        "purchasing_total_fuel_taxes_per_gallon": c.purchasing_total_fuel_taxes_per_gallon,
        "tank_size_gallons": c.tank_size_gallons,
        "start_date": c.start_date,
        "starting_beginning_fuel_balance": c.starting_beginning_fuel_balance,
        "current_fuel_cost_per_gallon": c.current_fuel_cost_per_gallon,
    }


def dict_to_constants(d: dict[str, Any]) -> SessionConstants:
    sd = d["start_date"]
    if isinstance(sd, str):
        sd = date.fromisoformat(sd)
    return SessionConstants(
        location=str(d["location"]),
        mvi_total_fuel_taxes_per_gallon=float(d["mvi_total_fuel_taxes_per_gallon"]),
        num_tanks=int(d["num_tanks"]),
        purchasing_total_fuel_taxes_per_gallon=float(d["purchasing_total_fuel_taxes_per_gallon"]),
        tank_size_gallons=float(d["tank_size_gallons"]),
        start_date=sd,
        starting_beginning_fuel_balance=float(d["starting_beginning_fuel_balance"]),
        current_fuel_cost_per_gallon=float(d["current_fuel_cost_per_gallon"]),
    )


def daily_entry_to_dict(e: DailyEntry) -> dict[str, Any]:
    return {
        "entry_date": e.entry_date.isoformat() if isinstance(e.entry_date, date) else e.entry_date,
        "usage_gallons": e.usage_gallons,
        "delivery_gallons": e.delivery_gallons,
        "daily_variance": e.daily_variance,
        "selling_price_per_gallon_before_taxes": e.selling_price_per_gallon_before_taxes,
        "purchasing_price_base": e.purchasing_price_base,
    }


def dict_to_daily_entry(d: dict[str, Any]) -> DailyEntry:
    ed = d["entry_date"]
    if isinstance(ed, str):
        ed = date.fromisoformat(ed)
    return DailyEntry(
        entry_date=ed,
        usage_gallons=float(d["usage_gallons"]),
        delivery_gallons=float(d["delivery_gallons"]),
        daily_variance=float(d["daily_variance"]),
        selling_price_per_gallon_before_taxes=float(d["selling_price_per_gallon_before_taxes"]),
        purchasing_price_base=float(d["purchasing_price_base"]),
    )


def entries_from_serializable(raw: List[dict[str, Any]]) -> List[DailyEntry]:
    return [dict_to_daily_entry(x) for x in raw]
