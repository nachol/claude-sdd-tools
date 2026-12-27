// Totals in cents, per category or month, of rows whose first one is the header.

const AMOUNT = /^(-?)(\d+)(?:\.(\d{1,2}))?$/;

function toCents(text) {
  const match = AMOUNT.exec(text);
  if (match === null) throw new RangeError('not an amount');
  const [, sign, whole, fraction = ''] = match;
  const cents = Number(whole) * 100 + Number(fraction.padEnd(2, '0'));
  return sign ? 0 - cents : cents; // 0 - 0 is 0, not -0
}

export function rollup(rows, { by = 'category' } = {}) {
  if (by !== 'category' && by !== 'month') {
    throw new RangeError('by must be "category" or "month"');
  }
  if (rows.length === 0) throw new RangeError('rows has no header');
  const [header, ...data] = rows;
  const columns = ['date', 'category', 'amount'].map((name) => header.indexOf(name));
  if (columns.includes(-1)) throw new RangeError('the header lacks a column');
  const [date, category, amount] = columns;
  const needed = Math.max(...columns) + 1;

  const totals = new Map();
  for (const row of data) {
    if (row.length < needed) throw new RangeError('a row is too short');
    const key = by === 'month' ? row[date].slice(0, 7) : row[category];
    totals.set(key, (totals.get(key) ?? 0) + toCents(row[amount]));
  }
  return [...totals.keys()].sort().map((key) => ({ key, cents: totals.get(key) }));
}
