"""Daily demand per product, with the quiet days filled in as zeros."""

import sqlite3

import pandas as pd

from stockrisk import ROOT

TEST_DAYS = 91  # the last 13 weeks are held back and replayed on the shelf wall


def read(db_path=ROOT / "data" / "sales.db") -> tuple[pd.DataFrame, pd.DataFrame]:
    """A day by product table of units sold, and each product's name and typical price."""
    db = sqlite3.connect(db_path)
    db.executescript((ROOT / "sql" / "demand.sql").read_text())
    daily = pd.read_sql("select sku, day, units, revenue from daily", db, parse_dates=["day"])
    names = pd.read_sql("select sku, name from products", db).set_index("sku")
    calendar = pd.date_range(daily.day.min(), daily.day.max())
    units = daily.pivot(index="day", columns="sku", values="units").reindex(calendar).fillna(0)
    totals = daily.groupby("sku")[["units", "revenue"]].sum()
    names["price"] = (totals.revenue / totals.units).round(2)
    return units, names


def pick(units: pd.DataFrame, count: int) -> list[str]:
    """Steady sellers worth stocking, chosen without looking at the test weeks."""
    history = units.iloc[:-TEST_DAYS]
    steady = history.columns[((history > 0).sum() >= 250) & ((history.iloc[-180:] > 0).sum() >= 60)]
    return list(history[steady].sum().sort_values(ascending=False).index[:count])
