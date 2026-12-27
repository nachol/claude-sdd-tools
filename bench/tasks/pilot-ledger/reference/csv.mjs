// Read CSV text into rows of strings.

export class CsvError extends Error {
  constructor(line) {
    super(`the quote opened on line ${line} is never closed`);
    this.name = 'CsvError';
    this.line = line;
  }
}

export function parseCsv(text) {
  const rows = [];
  let row = [];
  let field = '';
  let atStart = true; // nothing of the current field has been read
  let quoted = false;
  let line = 1;
  let quoteLine = 1;

  const endField = () => {
    row.push(field);
    field = '';
    atStart = true;
  };

  for (let i = 0; i < text.length; i += 1) {
    const char = text[i];
    if (quoted) {
      if (char === '"' && text[i + 1] === '"') {
        field += '"';
        i += 1;
      } else if (char === '"') {
        quoted = false;
      } else {
        field += char;
        if (char === '\n') line += 1;
      }
    } else if (char === '"' && atStart) {
      quoted = true;
      atStart = false;
      quoteLine = line;
    } else if (char === ',') {
      endField();
    } else if (char === '\n' || (char === '\r' && text[i + 1] === '\n')) {
      if (char === '\r') i += 1;
      line += 1;
      endField();
      rows.push(row);
      row = [];
    } else {
      field += char;
      atStart = false;
    }
  }

  if (quoted) throw new CsvError(quoteLine);
  if (row.length > 0 || !atStart) {
    endField();
    rows.push(row);
  }
  return rows;
}
