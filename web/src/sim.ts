// The same day by day replay as stockrisk/sim.py, so dragging the reorder line can rerun it instantly.

export const HOLDING_PER_YEAR = 0.25;
export const MARGIN = 0.4;
export const COVER_DAYS = 14;

export interface Guess {
  forecast: number[];
  spread: number;
}

export interface Product {
  sku: string;
  name: string;
  price: number;
  lead: number;
  demand: number[];
  model: Guess;
  naive: Guess;
}

export type Method = "model" | "naive";

export interface Run {
  stock: number[];
  onOrder: number[];
  ordered: number[];
  lost: number[];
  line: number[];
  holdingCost: number;
  lostCost: number;
}

const money = (x: number) => Math.round(x * 100) / 100;

export function replay(p: Product, method: Method, safety: number): Run {
  const { forecast, spread } = p[method];
  const lineAt = (i: number) => forecast[i] + safety * spread;
  const cover = (i: number) => (forecast[i] * COVER_DAYS) / (p.lead + 1);
  let stock = Math.max(Math.round(lineAt(0) + cover(0)), 0);
  const arrivals = new Map<number, number>();
  const run: Run = { stock: [], onOrder: [], ordered: [], lost: [], line: [], holdingCost: 0, lostCost: 0 };
  let held = 0;
  p.demand.forEach((wanted, day) => {
    stock += arrivals.get(day) ?? 0;
    arrivals.delete(day);
    const sold = Math.min(stock, wanted);
    stock -= sold;
    held += stock;
    const line = lineAt(day + 1);
    let coming = 0;
    for (const units of arrivals.values()) coming += units;
    let order = 0;
    if (stock + coming <= line && day + 1 < p.demand.length) {
      order = Math.max(Math.round(line + cover(day + 1) - stock - coming), 0);
      if (order) arrivals.set(day + p.lead, (arrivals.get(day + p.lead) ?? 0) + order);
    }
    run.stock.push(stock);
    run.onOrder.push(coming + order);
    run.ordered.push(order);
    run.lost.push(wanted - sold);
    run.line.push(line);
  });
  run.holdingCost = money((held * p.price * HOLDING_PER_YEAR) / 365);
  run.lostCost = money(run.lost.reduce((a, b) => a + b, 0) * p.price * MARGIN);
  return run;
}

export type Status = "out" | "risk" | "ok";

/** Out: nothing on the shelf. Risk: less than we expect to sell before a new order could land. */
export function status(p: Product, method: Method, run: Run, day: number): Status {
  if (run.stock[day] === 0) return "out";
  return run.stock[day] < p[method].forecast[day + 1] ? "risk" : "ok";
}
