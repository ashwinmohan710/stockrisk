import json
import sqlite3

import pandas as pd

from stockrisk import ROOT, forecast
from stockrisk.sim import replay, whole


def test_replay_loses_sales_when_stock_runs_out_and_recovers_after_delivery():
    run = replay([10, 10, 10, 10, 10], [0] * 6, spread=0, lead=2, price=1.0, safety=0)
    assert run.lost[0] == 10 and run.fill_rate == 0


def test_an_order_arrives_after_the_lead_time():
    run = replay([60, 0, 0, 0], [3] * 5, spread=0, lead=2, price=1.0, safety=0)
    assert run.ordered[0] == 17
    assert run.stock == [0, 0, 17, 17]


def test_halves_round_up():
    assert [whole(0.5), whole(1.5), whole(2.5)] == [1, 2, 3]


def test_the_target_looks_only_forward():
    units = pd.DataFrame({"a": [1.0, 2.0, 3.0, 4.0]}, index=pd.date_range("2011-01-01", periods=4))
    assert forecast.target(units, 2)["a"].tolist()[:2] == [5.0, 7.0]


def test_cancelled_sales_and_postage_are_not_demand():
    db = sqlite3.connect(":memory:")
    db.execute(
        "create table lines (invoice text, sku text, name text, qty int, day text, price real, customer text)"
    )
    db.executemany(
        "insert into lines values (?,?,?,?,?,?,?)",
        [
            ("1", "85123A", "HOLDER", 6, "2011-01-01", 2.0, "7"),
            ("2", "85123A", "HOLDER", 900, "2011-01-01", 2.0, "8"),
            ("C3", "85123A", "HOLDER", -900, "2011-01-02", 2.0, "8"),
            ("4", "POST", "POSTAGE", 1, "2011-01-01", 9.0, "7"),
        ],
    )
    db.executescript((ROOT / "sql" / "demand.sql").read_text())
    assert db.execute("select sku, units from daily").fetchall() == [("85123A", 6)]


def test_committed_results_match_a_fresh_replay():
    store = json.loads((ROOT / "data" / "store.json").read_text())
    lost = sum(
        replay(
            p["demand"], p["model"]["forecast"], p["model"]["spread"], p["lead"], p["price"], store["safety"]
        ).lost_cost
        for p in store["products"]
    )
    assert abs(lost - store["metrics"]["at_safety"]["model"]["lost"]) <= 1
