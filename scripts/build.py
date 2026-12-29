"""Train the forecast, replay the held back weeks and write what the app and Power BI read.

python -m scripts.build
"""

import csv
import json

import numpy as np

from stockrisk import ROOT, demand, forecast
from stockrisk.sim import replay

SHELF = 40  # products on the wall
TRAIN_POOL = 400  # products the model learns from
LEAD_DAYS = (5, 21)  # supplier lead times are not in the data, so they are drawn from this range
SAFETY = 1.65  # the textbook buffer for a 95% service level, not tuned on the test weeks
CURVE = [round(0.25 * i, 2) for i in range(13)]


def main():
    units, names = demand.read()
    shelf = demand.pick(units, SHELF)
    pool = demand.pick(units, TRAIN_POOL)
    leads = dict(
        zip(
            shelf,
            np.random.default_rng(7).integers(LEAD_DAYS[0], LEAD_DAYS[1] + 1, SHELF).tolist(),
            strict=True,
        )
    )
    horizons = sorted({lead + forecast.REVIEW for lead in leads.values()})

    start = len(units) - demand.TEST_DAYS
    checkpoint = start - demand.TEST_DAYS
    days = units.index[start:]
    evenings = units.index[start - 1 :]  # the close of the day before each test day, plus the last one

    early = forecast.train(units[pool], horizons, units.index[checkpoint - 1])
    final = forecast.train(units[pool], horizons, units.index[start - 1])

    guesses, spreads = {}, {}
    for h in horizons:
        truth = forecast.target(units[pool], h)
        for method, table in (
            ("model", forecast.predict(early, units[pool], h)),
            ("naive", forecast.naive(units[pool], h)),
        ):
            # How wrong each method was on the weeks before the test sets the size of its safety buffer.
            window = slice(units.index[checkpoint], units.index[start - 1 - h])
            spreads[method, h] = (truth.loc[window] - table.loc[window]).std()
        guesses["model", h] = forecast.predict(final, units[pool], h).loc[evenings]
        guesses["naive", h] = forecast.naive(units[pool], h).loc[evenings]

    errors = {"model": 0.0, "naive": 0.0}
    actual = 0.0
    curves = {
        m: [{"safety": k, "holding": 0.0, "lost": 0.0, "missed_units": 0} for k in CURVE] for m in errors
    }
    at_default = {m: {"holding": 0.0, "lost": 0.0, "missed_units": 0} for m in errors}
    products, rows = [], []
    for sku in shelf:
        lead, h = leads[sku], leads[sku] + forecast.REVIEW
        sold = units[sku].iloc[start:].astype(int).tolist()
        price = float(names.price[sku])
        truth = forecast.target(units[pool], h)[sku].loc[evenings].dropna()
        actual += truth.sum()
        item = {
            "sku": sku,
            "name": names.name[sku].strip().title(),
            "price": price,
            "lead": lead,
            "demand": sold,
        }
        for method in errors:
            line = [round(float(v), 1) for v in guesses[method, h][sku]]
            spread = round(float(spreads[method, h][sku]), 1)
            errors[method] += float((truth - guesses[method, h][sku].loc[truth.index]).abs().sum())
            item[method] = {"forecast": line, "spread": spread}
            for point in curves[method]:
                run = replay(sold, line, spread, lead, price, point["safety"])
                point["holding"] += run.holding_cost
                point["lost"] += run.lost_cost
                point["missed_units"] += sum(run.lost)
            run = replay(sold, line, spread, lead, price, SAFETY)
            at_default[method]["holding"] += run.holding_cost
            at_default[method]["lost"] += run.lost_cost
            at_default[method]["missed_units"] += sum(run.lost)
            if method == "model":
                for i, day in enumerate(days):
                    rows.append(
                        [
                            day.date(),
                            sku,
                            item["name"],
                            sold[i],
                            line[i],
                            run.stock[i],
                            run.ordered[i],
                            run.lost[i],
                            round(run.lost[i] * price * 0.4, 2),
                        ]
                    )
        products.append(item)

    for table in curves.values():
        for point in table:
            point["holding"], point["lost"] = round(point["holding"]), round(point["lost"])
    total_units = sum(sum(p["demand"]) for p in products)
    metrics = {
        "products": len(products),
        "days": demand.TEST_DAYS,
        "units_wanted": int(total_units),
        "forecast_error": {m: round(e / actual, 3) for m, e in errors.items()},
        "safety": SAFETY,
        "at_safety": {
            m: {
                "holding": round(v["holding"]),
                "lost": round(v["lost"]),
                "filled": round(1 - v["missed_units"] / total_units, 3),
            }
            for m, v in at_default.items()
        },
        "curves": curves,
    }
    store = {
        "days": [str(d.date()) for d in days],
        "safety": SAFETY,
        "products": products,
        "metrics": metrics,
    }
    (ROOT / "data" / "store.json").write_text(json.dumps(store, separators=(",", ":")))
    with open(ROOT / "powerbi" / "daily.csv", "w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(
            [
                "date",
                "sku",
                "product",
                "units_wanted",
                "forecast_lead_time_demand",
                "stock_at_close",
                "units_ordered",
                "units_missed",
                "margin_lost_gbp",
            ]
        )
        writer.writerows(rows)
    print(json.dumps({k: v for k, v in metrics.items() if k != "curves"}, indent=1))
    for method, table in curves.items():
        print(method, [(p["safety"], p["holding"] + p["lost"]) for p in table])


if __name__ == "__main__":
    main()
