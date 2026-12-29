import "@fontsource/barlow-condensed/400.css";
import "@fontsource/barlow-condensed/600.css";
import "@fontsource/barlow-condensed/700.css";
import { StrictMode, useEffect, useMemo, useRef, useState } from "react";
import { createRoot } from "react-dom/client";
import { replay, status, type Method, type Product, type Run } from "./sim.ts";
import "./style.css";

interface Store {
  days: string[];
  safety: number;
  products: Product[];
  metrics: { forecast_error: Record<Method, number> };
}

const MAX_SAFETY = 3;
const pounds = (x: number) => `£${Math.round(x).toLocaleString("en-GB")}`;
const units = (x: number) => Math.round(x).toLocaleString("en-GB");
const dateText = (iso: string) => new Date(`${iso}T00:00:00`).toLocaleDateString("en-GB", { weekday: "short", day: "numeric", month: "short", year: "numeric" });

function capacity(run: Run): number {
  return Math.max(1, ...run.stock, ...run.line);
}

function Bin({ product, run, day, method, selected, onSelect }: { product: Product; run: Run; day: number; method: Method; selected: boolean; onSelect: () => void }) {
  const state = status(product, method, run, day);
  const full = capacity(run);
  const boxes = run.stock[day] === 0 ? 0 : Math.max(1, Math.round((run.stock[day] / full) * 20));
  return (
    <button className={`bin ${state} ${selected ? "selected" : ""}`} onClick={onSelect} title={`${product.name}: ${units(run.stock[day])} in stock`} aria-pressed={selected}>
      <span className="space">
        <span className="boxes">
          {Array.from({ length: boxes }, (_, i) => (
            <i key={i} />
          ))}
        </span>
        <span className="line" style={{ bottom: `${Math.min(100, (Math.max(run.line[day], 0) / full) * 100)}%` }} />
        {state === "out" && <span className="empty">SOLD OUT</span>}
        {run.onOrder[day] > 0 && <span className="truck">on order</span>}
      </span>
      <span className="tag">{product.name}</span>
    </button>
  );
}

function History({ product, run, day, safety, method, days, onSafety }: { product: Product; run: Run; day: number; safety: number; method: Method; days: string[]; onSafety: (k: number) => void }) {
  const svg = useRef<SVGSVGElement>(null);
  const [top, setTop] = useState<number | null>(null);
  const W = 600;
  const H = 240;
  const n = run.stock.length;
  // The scale holds still while the line is being dragged.
  const full = top ?? capacity(run) * 1.15;
  const x = (i: number) => (i / (n - 1)) * W;
  const y = (v: number) => H - (Math.max(0, v) / full) * H;
  const path = (values: number[]) => values.map((v, i) => `${i ? "L" : "M"}${x(i).toFixed(1)} ${y(v).toFixed(1)}`).join("");
  const spread = product[method].spread;

  function drag(clientY: number) {
    const box = svg.current!.getBoundingClientRect();
    const wanted = (1 - (clientY - box.top) / box.height) * full;
    const k = (wanted - product[method].forecast[day + 1]) / (spread || 1);
    onSafety(Math.round(Math.min(MAX_SAFETY, Math.max(0, k)) * 20) / 20);
  }

  return (
    <div className="history">
      <svg
        ref={svg}
        viewBox={`0 0 ${W} ${H}`}
        preserveAspectRatio="none"
        role="slider"
        tabIndex={0}
        aria-label="Reorder line buffer for this product"
        aria-valuemin={0}
        aria-valuemax={MAX_SAFETY}
        aria-valuenow={safety}
        onPointerDown={(e) => {
          e.currentTarget.setPointerCapture(e.pointerId);
          setTop(full);
          drag(e.clientY);
        }}
        onPointerMove={(e) => e.currentTarget.hasPointerCapture(e.pointerId) && drag(e.clientY)}
        onPointerUp={() => setTop(null)}
        onKeyDown={(e) => {
          const step = e.key === "ArrowUp" ? 0.1 : e.key === "ArrowDown" ? -0.1 : 0;
          if (step) {
            e.preventDefault();
            onSafety(Math.round(Math.min(MAX_SAFETY, Math.max(0, safety + step)) * 20) / 20);
          }
        }}
      >
        <path className="area" d={`${path(run.stock)}L${W} ${H}L0 ${H}Z`} />
        {run.lost.map((lost, i) => (lost > 0 ? <rect key={i} className="miss" x={x(i) - 3} y={H - 10} width="6" height="10" /> : null))}
        <path className="reorder" d={path(run.line)} />
        <line className="today" x1={x(day)} x2={x(day)} y1="0" y2={H} />
      </svg>
      <div className="axis">
        <span>{dateText(days[0])}</span>
        <span>{dateText(days[n - 1])}</span>
      </div>
      <p className="key">
        <b className="k-stock" /> stock on the shelf <b className="k-line" /> reorder line, drag it <b className="k-miss" /> days with missed sales
      </p>
    </div>
  );
}

function CostCurve({ products, method, safety, onSafety }: { products: Product[]; method: Method; safety: number; onSafety: (k: number) => void }) {
  const points = useMemo(
    () =>
      Array.from({ length: 31 }, (_, i) => {
        const k = i / 10;
        const runs = products.map((p) => replay(p, method, k));
        const holding = runs.reduce((s, r) => s + r.holdingCost, 0);
        const lost = runs.reduce((s, r) => s + r.lostCost, 0);
        return { k, holding, lost, total: holding + lost };
      }),
    [products, method],
  );
  const best = points.reduce((a, b) => (b.total < a.total ? b : a));
  const top = Math.max(...points.map((p) => p.total));
  const x = (k: number) => (k / MAX_SAFETY) * 300;
  const y = (v: number) => 110 - (v / top) * 104;
  const path = (get: (p: (typeof points)[number]) => number) => points.map((p, i) => `${i ? "L" : "M"}${x(p.k)} ${y(get(p)).toFixed(1)}`).join("");
  return (
    <div className="curve">
      <svg viewBox="0 0 300 112" aria-label="Cost at each buffer size">
        <path className="c-hold" d={path((p) => p.holding)} />
        <path className="c-lost" d={path((p) => p.lost)} />
        <path className="c-total" d={path((p) => p.total)} />
        <circle cx={x(best.k)} cy={y(best.total)} r="4" />
        <line x1={x(safety)} x2={x(safety)} y1="0" y2="112" />
      </svg>
      <p className="key">
        <b className="k-total" /> total <b className="k-hold" /> holding stock <b className="k-miss" /> missed sales
      </p>
      <button className="link" onClick={() => onSafety(best.k)}>
        Cheapest in hindsight: buffer {best.k.toFixed(1)}, {pounds(best.total)}
      </button>
    </div>
  );
}

function App() {
  const [store, setStore] = useState<Store | null>(null);
  const [failed, setFailed] = useState(false);
  const [day, setDay] = useState(0);
  const [playing, setPlaying] = useState(false);
  const [safety, setSafety] = useState(1.65);
  const [own, setOwn] = useState<Record<string, number>>({});
  const [method, setMethod] = useState<Method>("model");
  const [sku, setSku] = useState("");

  useEffect(() => {
    fetch("/api/store")
      .then((r) => (r.ok ? r.json() : Promise.reject()))
      .then((s: Store) => {
        setStore(s);
        setSafety(s.safety);
        setSku(s.products[0].sku);
      })
      .catch(() => setFailed(true));
  }, []);

  const runs = useMemo(() => store?.products.map((p) => replay(p, method, own[p.sku] ?? safety)) ?? [], [store, method, safety, own]);
  const last = (store?.days.length ?? 1) - 1;

  useEffect(() => {
    if (!playing) return;
    const timer = setInterval(() => setDay((d) => Math.min(d + 1, last)), 260);
    return () => clearInterval(timer);
  }, [playing, last]);
  useEffect(() => {
    if (day >= last) setPlaying(false);
  }, [day, last]);

  if (failed) return <p className="loading">Could not open the stockroom. Run python -m scripts.build, then restart the server.</p>;
  if (!store) return <p className="loading">Unlocking the stockroom</p>;

  const index = Math.max(0, store.products.findIndex((p) => p.sku === sku));
  const product = store.products[index];
  const run = runs[index];
  const soFar = (values: number[]) => values.slice(0, day + 1).reduce((a, b) => a + b, 0);
  const missed = runs.reduce((s, r, i) => s + soFar(r.lost) * store.products[i].price * 0.4, 0);
  const holding = runs.reduce((s, r, i) => s + (soFar(r.stock) * store.products[i].price * 0.25) / 365, 0);
  const empty = runs.filter((r) => r.stock[day] === 0).length;
  const risk = store.products.filter((p, i) => status(p, method, runs[i], day) === "risk").length;
  const mine = own[product.sku];

  return (
    <main>
      <header>
        <h1>StockRisk</h1>
        <p>Forty real products, thirteen weeks up to Christmas 2011. Press play and watch the shelves.</p>
      </header>

      <div className="bar">
        <button
          className="play"
          onClick={() => {
            if (!playing && day >= last) setDay(0);
            setPlaying(!playing);
          }}
        >
          {playing ? "Pause" : day >= last ? "Replay" : "Play"}
        </button>
        <div className="clock">
          <strong>{dateText(store.days[day])}</strong>
          <input type="range" min={0} max={last} value={day} onChange={(e) => setDay(Number(e.target.value))} aria-label="Day" />
        </div>
        <dl>
          <div className="bad">
            <dt>Sold out</dt>
            <dd>{empty}</dd>
          </div>
          <div className="warn">
            <dt>At risk</dt>
            <dd>{risk}</dd>
          </div>
          <div>
            <dt>Missed sales</dt>
            <dd>{pounds(missed)}</dd>
          </div>
          <div>
            <dt>Holding cost</dt>
            <dd>{pounds(holding)}</dd>
          </div>
        </dl>
      </div>

      <div className="floor">
        <section className="wall" aria-label="Shelf wall">
          {store.products.map((p, i) => (
            <Bin key={p.sku} product={p} run={runs[i]} day={day} method={method} selected={p.sku === product.sku} onSelect={() => setSku(p.sku)} />
          ))}
        </section>

        <aside>
          <div className="clipboard">
            <h2>Every shelf</h2>
            <label>
              Safety buffer <b>{safety.toFixed(2)}</b>
              <input
                type="range"
                min={0}
                max={MAX_SAFETY}
                step={0.05}
                value={safety}
                onChange={(e) => {
                  setSafety(Number(e.target.value));
                  setOwn({});
                }}
              />
            </label>
            <div className="methods" role="group" aria-label="Forecast method">
              {(["model", "naive"] as Method[]).map((m) => (
                <button key={m} aria-pressed={method === m} onClick={() => setMethod(m)}>
                  {m === "model" ? "XGBoost forecast" : "4 week average"}
                </button>
              ))}
            </div>
            <CostCurve
              products={store.products}
              method={method}
              safety={safety}
              onSafety={(k) => {
                setSafety(k);
                setOwn({});
              }}
            />
          </div>
        </aside>
      </div>

      <section className="detail">
        <div>
          <p className="code">Product {product.sku}</p>
          <h2>{product.name}</h2>
          <p>
            {pounds(run.stock[day] * product.price)} on the shelf ({units(run.stock[day])} units). Supplier takes {product.lead} days. £{product.price.toFixed(2)} each.
          </p>
          <p>
            Over the thirteen weeks: {units(run.lost.reduce((a, b) => a + b, 0))} units missed, {pounds(run.lostCost)} margin lost, {pounds(run.holdingCost)} holding cost.
          </p>
          <p>
            Buffer for this product: <b>{(mine ?? safety).toFixed(2)}</b>
            {mine !== undefined && (
              <button className="link" onClick={() => setOwn(({ [product.sku]: _, ...rest }) => rest)}>
                use the shared buffer
              </button>
            )}
          </p>
        </div>
        <History product={product} run={run} day={day} safety={mine ?? safety} method={method} days={store.days} onSafety={(k) => setOwn((o) => ({ ...o, [product.sku]: k }))} />
      </section>

      <footer>
        <p>
          Sales are real (UCI Online Retail II, a UK gift wholesaler). Supplier lead times are not in that data, so each one is drawn at random from 5 to 21 days. Holding costs 25% of
          price a year and a missed sale loses 40% of price; both are assumptions. The forecast was trained only on sales before the replay starts. Its error is{" "}
          {Math.round(store.metrics.forecast_error.model * 100)}% of units, against {Math.round(store.metrics.forecast_error.naive * 100)}% for the four week average. That small edge does not save money here: at the same buffer the simple average lost fewer sales in this run up to Christmas. Switch the forecast method to see it.
        </p>
      </footer>
    </main>
  );
}

createRoot(document.getElementById("root")!).render(
  <StrictMode>
    <App />
  </StrictMode>,
);
