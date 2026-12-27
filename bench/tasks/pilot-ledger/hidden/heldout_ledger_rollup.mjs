import { test } from 'node:test';
import assert from 'node:assert';
import { rollup } from '../rollup.mjs';

const HEADER = ['date', 'category', 'amount'];
const row = (amount, category = 'a', date = '2024-01-05') => [date, category, amount];
const table = (...rows) => [HEADER, ...rows];
const rejects = (call, label) => assert.throws(call, RangeError, label);

test('columns in any order, others ignored, default is category', () => {
  const rows = [
    ['note', 'amount', 'category', 'date'],
    ['x', '2', 'food', '2024-01-05'],
    ['y', '3.5', 'rent', '2024-02-05'],
    ['z', '1', 'food', '2024-02-09'],
  ];
  const expected = [{ key: 'food', cents: 300 }, { key: 'rent', cents: 350 }];
  assert.deepStrictEqual(rollup(rows), expected);
  assert.deepStrictEqual(rollup(rows, {}), expected);
  assert.deepStrictEqual(rollup(rows, { by: 'category' }), expected);
});

test('by month', () => {
  const rows = table(
    row('1', 'a', '2024-02-01'),
    row('2', 'b', '2023-12-31'),
    row('3', 'c', '2024-02-29'),
  );
  assert.deepStrictEqual(rollup(rows, { by: 'month' }), [
    { key: '2023-12', cents: 200 },
    { key: '2024-02', cents: 400 },
  ]);
});

test('category keys are kept as they are and sorted by plain string order', () => {
  const rows = table(row('1', 'a'), row('1', 'Z'), row('1', ''), row('1', ' a'));
  assert.deepStrictEqual(rollup(rows), [
    { key: '', cents: 100 },
    { key: ' a', cents: 100 },
    { key: 'Z', cents: 100 },
    { key: 'a', cents: 100 },
  ]);
});

test('cents are exact integers', () => {
  const rows = table(row('0.10', 'a'), row('0.20', 'a'), row('1.15', 'b'), row('0.07', 'c'),
    row('007.5', 'd'), row('-2.29', 'e'), row('1', 'e'));
  assert.deepStrictEqual(rollup(rows), [
    { key: 'a', cents: 30 },
    { key: 'b', cents: 115 },
    { key: 'c', cents: 7 },
    { key: 'd', cents: 750 },
    { key: 'e', cents: -129 },
  ]);
});

test('a zero total is never -0', () => {
  const rows = table(row('-0', 'a'), row('-0.00', 'b'), row('1', 'c'), row('-1', 'c'));
  assert.deepStrictEqual(rollup(rows), [
    { key: 'a', cents: 0 },
    { key: 'b', cents: 0 },
    { key: 'c', cents: 0 },
  ]);
});

test('text that is not an amount', () => {
  const bad = ['', '.5', '5.', '+5', ' 5', '5 ', '1.234', '1,000', '1e2', '0x10', '-', '--1', 'abc'];
  for (const amount of bad) {
    rejects(() => rollup(table(row(amount))), JSON.stringify(amount));
  }
});

test('short data rows', () => {
  rejects(() => rollup(table(['2024-01-05', 'a'])), 'no amount');
  const dateLast = ['category', 'amount', 'date'];
  rejects(() => rollup([dateLast, ['a', '1']]), 'no date, by category');
  rejects(() => rollup([dateLast, ['a', '1']], { by: 'month' }), 'no date, by month');
});

test('extra fields and a short row outside the three columns are accepted', () => {
  const rows = [[...HEADER, 'note'], row('1'), [...row('2'), 'n', 'more']];
  assert.deepStrictEqual(rollup(rows), [{ key: 'a', cents: 300 }]);
});

test('other values of by', () => {
  for (const by of ['date', 'Month', '']) {
    rejects(() => rollup(table(row('1')), { by }), JSON.stringify(by));
  }
});

test('missing header or header name', () => {
  rejects(() => rollup([]), 'no rows');
  for (const name of HEADER) {
    // Another column takes its place, so the data row is not short.
    const header = HEADER.map((other) => (other === name ? 'note' : other));
    rejects(() => rollup([header, row('1')]), `without ${name}`);
  }
  assert.deepStrictEqual(rollup([HEADER]), []);
});

test('rows are not changed', () => {
  const rows = table(row('2', 'b'), row('1', 'a'));
  const copy = structuredClone(rows);
  assert.deepStrictEqual(rollup(rows), [{ key: 'a', cents: 100 }, { key: 'b', cents: 200 }]);
  assert.deepStrictEqual(rows, copy);
});

test('large totals stay exact', () => {
  const rows = table(row('90071992547409.90'), row('0.01'));
  assert.deepStrictEqual(rollup(rows), [{ key: 'a', cents: Number.MAX_SAFE_INTEGER }]);
});
