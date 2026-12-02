import { test } from 'node:test';
import * as assert from 'node:assert';
import { linearScale, bandScale, niceTicks, donutSlices, arcPath, sparklinePath, moneyFormatter, heatmapLayout, heatLevel } from './math.ts';

test('linearScale', () => {
  const scale = linearScale([0, 100], [0, 500]);
  assert.strictEqual(scale(50), 250);
});

test('bandScale', () => {
  const scale = bandScale(['A', 'B'], [0, 100], 0);
  assert.strictEqual(scale('A'), 0);
  assert.strictEqual(scale.bandwidth, 50);
});

test('niceTicks', () => {
  assert.deepEqual(niceTicks(100, 5), [0, 20, 40, 60, 80]);
  assert.deepEqual(niceTicks(0, 5), [0, 0, 0, 0, 0]);
  assert.deepEqual(niceTicks(-10, 5), [0, 0, 0, 0, 0]);
});

test('donutSlices', () => {
  assert.deepEqual(donutSlices([10, 10]), [{ start: 0, end: 0.5, share: 0.5 }, { start: 0.5, end: 1, share: 0.5 }]);
  assert.deepEqual(donutSlices([]), []);
  assert.deepEqual(donutSlices([0, 0]), []);
  assert.deepEqual(donutSlices([-10, 10]), [{ start: 0, end: 0.5, share: 0.5 }, { start: 0.5, end: 1, share: 0.5 }]);
  assert.deepEqual(donutSlices([10]), [{ start: 0, end: 1, share: 1 }]);
});

test('arcPath', () => {
  assert.ok(arcPath(50, 50, 40, 0, 0.5).startsWith('M'));
});

test('sparklinePath', () => {
  assert.strictEqual(sparklinePath([10, 20], 100, 50), 'M 0 50 L 100 0');
  assert.strictEqual(sparklinePath([10], 100, 50), '');
  assert.strictEqual(sparklinePath([], 100, 50), '');
  assert.strictEqual(sparklinePath([10, 10], 100, 50), 'M 0 50 L 100 50');
});

test('heatmapLayout', () => {
  assert.deepEqual(heatmapLayout(2024, 0)[0], { day: 1, col: 0, row: 0 });
  assert.strictEqual(heatmapLayout(2024, 1).length, 29);
  assert.deepEqual(heatmapLayout(2024, 4)[0], { day: 1, col: 0, row: 2 });
  assert.strictEqual(heatmapLayout(2023, 1).length, 28);
});

test('heatLevel', () => {
  const vals = [0, 10, 20, 30, 40];
  assert.strictEqual(heatLevel(0, vals), 0);
  assert.strictEqual(heatLevel(5, vals), 1);
  assert.strictEqual(heatLevel(15, vals), 2);
  assert.strictEqual(heatLevel(40, vals), 4);
  assert.strictEqual(heatLevel(0, []), 0);
  assert.strictEqual(heatLevel(10, [0, 0, 0]), 0);
});

test('moneyFormatter', () => {
  assert.strictEqual(moneyFormatter(100), '₹100');
  assert.strictEqual(moneyFormatter(-1500), '-₹1.5K');
  assert.strictEqual(moneyFormatter(200000), '₹2.0L');
  assert.strictEqual(moneyFormatter(10000000), '₹1.0Cr');
  assert.strictEqual(moneyFormatter(-10000000), '-₹1.0Cr');
  assert.strictEqual(moneyFormatter(50000000), '₹5.0Cr');
});
