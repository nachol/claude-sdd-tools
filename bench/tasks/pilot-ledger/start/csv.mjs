// Read CSV text into rows of strings.

export function parseCsv(text) {
  return text.split('\n').filter((line) => line !== '').map((line) => line.split(','));
}
