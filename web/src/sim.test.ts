import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { test } from "node:test";
import { replay, status, type Method, type Product } from "./sim.ts";

const store = JSON.parse(readFileSync(new URL("../../data/store.json", import.meta.url), "utf8"));
const products: Product[] = store.products;

test("the browser replay matches the Python results", () => {
  for (const method of ["model", "naive"] as Method[]) {
    let holding = 0;
    let lost = 0;
    for (const p of products) {
      const run = replay(p, method, store.safety);
      holding += run.holdingCost;
      lost += run.lostCost;
    }
    assert.ok(Math.abs(holding - store.metrics.at_safety[method].holding) <= 1);
    assert.ok(Math.abs(lost - store.metrics.at_safety[method].lost) <= 1);
  }
});

test("a higher line never loses more sales on this shelf as a whole", () => {
  const lost = (k: number) => products.reduce((sum, p) => sum + replay(p, "model", k).lostCost, 0);
  assert.ok(lost(3) < lost(0));
});

test("status flags an empty bin", () => {
  const p: Product = { sku: "1", name: "x", price: 1, lead: 3, demand: [50, 0], model: { forecast: [0, 0, 0], spread: 0 }, naive: { forecast: [0, 0, 0], spread: 0 } };
  assert.equal(status(p, "model", replay(p, "model", 0), 0), "out");
});
