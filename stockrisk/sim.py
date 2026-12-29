"""Replay the test weeks one day at a time under a reorder rule."""

import math
from dataclasses import dataclass

HOLDING_PER_YEAR = 0.25  # cost of keeping one unit on the shelf for a year, as a share of its price
MARGIN = 0.4  # profit lost on a sale we could not make, as a share of its price
COVER_DAYS = 14  # each order tops stock up to two weeks of demand above the reorder line


@dataclass
class Run:
    stock: list[int]
    ordered: list[int]
    lost: list[int]
    holding_cost: float
    lost_cost: float
    fill_rate: float


def whole(x: float) -> int:
    return math.floor(x + 0.5)  # rounds halves up, the same way the browser does


def reorder_line(forecast: float, spread: float, safety: float) -> float:
    return forecast + safety * spread


def replay(demand, forecast, spread: float, lead: int, price: float, safety: float) -> Run:
    """`forecast[i]` is what was expected before day i opened, over lead + 1 days. It has one more
    entry than `demand`, so the order decision at the close of a day can use that day's sales."""
    cover = lambda i: forecast[i] * COVER_DAYS / (lead + 1)  # noqa: E731
    stock = whole(reorder_line(forecast[0], spread, safety) + cover(0))
    stock = max(stock, 0)
    arrivals: dict[int, int] = {}
    held, stocks, orders, losses = 0.0, [], [], []
    for day, wanted in enumerate(demand):
        stock += arrivals.pop(day, 0)
        sold = min(stock, wanted)
        stock -= sold
        losses.append(wanted - sold)
        held += stock
        line = reorder_line(forecast[day + 1], spread, safety)
        position = stock + sum(arrivals.values())
        order = 0
        if position <= line and day + 1 < len(demand):
            order = max(whole(line + cover(day + 1) - position), 0)
            if order:
                # The order is placed tonight and unloads `lead` days later.
                arrivals[day + lead] = arrivals.get(day + lead, 0) + order
        stocks.append(stock)
        orders.append(order)
    total = sum(demand)
    return Run(
        stock=stocks,
        ordered=orders,
        lost=losses,
        holding_cost=round(held * price * HOLDING_PER_YEAR / 365, 2),
        lost_cost=round(sum(losses) * price * MARGIN, 2),
        fill_rate=1 - sum(losses) / total if total else 1.0,
    )
