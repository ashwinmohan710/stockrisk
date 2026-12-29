# StockRisk

A stockroom you can watch. Forty real products sit on a shelf wall, and thirteen weeks of actual orders
drain it day by day. Bins flash when they are about to run short, turn red when they sell out, and refill
when a delivery lands. Drag the reorder line to trade the cost of holding stock against the cost of
running out.

![The shelf wall mid replay](docs/shelves.png)

## How it works

- **Data.** 1,067,371 invoice lines from [UCI Online Retail II](https://archive.ics.uci.edu/dataset/502/online+retail+ii)
  (CC BY 4.0), a UK gift wholesaler. They are streamed into SQLite, and [sql/demand.sql](sql/demand.sql) turns
  them into daily demand, dropping postage lines and sales that were later cancelled.
- **Forecast.** XGBoost predicts how each product's demand over the supplier lead time will compare with the
  last four weeks, using recent trend, the same stretch a year earlier and weeks left until Christmas.
- **Reorder rule.** Reorder line = forecast + buffer x how wrong the forecast usually is. When stock plus
  what is on order falls to the line, order two weeks of demand above it.
- **Replay.** The rule runs in Python for the results and in TypeScript in the browser, so dragging the line
  reruns it instantly. A test checks that the two agree.

![One product with its draggable reorder line](docs/product.png)

## Results

Last 13 weeks of the data (10 Sep to 9 Dec 2011), never used for training. Buffer 1.65, the textbook value
for a 95% service level.

| | XGBoost | 4 week average |
| --- | --- | --- |
| Forecast error (share of units) | 42.5% | 44.4% |
| Demand filled from the shelf | 95.4% | 96.5% |
| Holding cost | £4,022 | £3,891 |
| Margin lost to missed sales | £3,957 | £3,079 |

The simple average wins on money. XGBoost is a little more accurate on the forecast itself, but in the run up
to Christmas that did not turn into fewer missed sales: the average's larger errors gave it bigger buffers,
and extra stock paid off in those weeks. One season of history before the test is thin for a model to learn
a holiday peak.

## What is assumed

- Supplier lead times are not in the data. Each product gets one drawn at random from 5 to 21 days.
- Holding a unit for a year costs 25% of its price. A missed sale loses 40% of its price.
- A day's sales stand in for demand. The data cannot show what people wanted and could not buy.

## Run it

Needs Python 3.10+ and Node 22.

```sh
pip install -r requirements.txt
cd web && npm install && npm run build && cd ..
uvicorn stockrisk.api:app --port 8121
```

Open http://localhost:8121. The results are committed, so that is all you need. To rebuild them from the raw
data (a 45 MB download and several minutes):

```sh
python -m scripts.load
python -m scripts.build
```

A Power BI version of the numbers is described in [powerbi/](powerbi/README.md).

## Tests

```sh
pip install -r requirements-dev.txt
pytest
cd web && npm test
```
