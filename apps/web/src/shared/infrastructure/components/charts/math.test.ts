import test from "node:test";
import assert from "node:assert/strict";
import { linearScale, bandScale, moneyFormatter } from "./math.ts";

test("linearScale", () => {
  const scale = linearScale([0, 100], [0, 500]);
  assert.strictEqual(scale(50), 250);
  assert.strictEqual(scale(0), 0);
  assert.strictEqual(scale(100), 500);
});

test("bandScale", () => {
  const scale = bandScale(["A", "B"], [0, 100], 0);
  assert.strictEqual(scale("A"), 0);
  assert.strictEqual(scale("B"), 50);
});

test("moneyFormatter", () => {
  assert.strictEqual(moneyFormatter(100), "₹100");
  assert.strictEqual(moneyFormatter(1500), "₹1.5K");
  assert.strictEqual(moneyFormatter(200000), "₹2.0L");
});
