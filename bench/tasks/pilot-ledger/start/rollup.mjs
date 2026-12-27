// Totals per category of rows whose first one is the header.

export function rollup(rows) {
  const [header, ...data] = rows;
  const category = header.indexOf('category');
  const amount = header.indexOf('amount');
  const totals = new Map();
  for (const row of data) {
    totals.set(row[category], (totals.get(row[category]) ?? 0) + Number(row[amount]));
  }
  return [...totals].map(([key, total]) => ({ key, cents: total * 100 }));
}
