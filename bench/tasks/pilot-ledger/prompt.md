Complete the two JavaScript modules `csv.mjs` and `rollup.mjs`, at the top level
of the project. They run on Node.js. Use JavaScript and the standard library
only. Both modules use named exports: `csv.mjs` exports `parseCsv` and
`CsvError`, and `rollup.mjs` exports `rollup`. The current code is a first,
naive version of `parseCsv` and `rollup`.

**`parseCsv(text)`**

`text` is always a string. The function returns an array of rows, and each row is
an array of strings.

- Fields are separated by commas. Rows end with LF or CRLF. A carriage return
  that is not followed by a line feed is an ordinary character.
- A line break at the end of the text adds no row. Empty text gives `[]`.
- An empty line before the end of the text is a row with one empty string, so
  `"\n"` gives `[[""]]` and `"a\n\n"` gives `[["a"], [""]]`. A comma at the end
  of a row adds an empty field, so
  `"a,"` gives `[["a", ""]]`.
- A field that starts with a double quote is a quoted field. It can hold commas,
  line breaks and `""`, which stands for one quote. Its other content is kept as
  written, CRLF included. The surrounding quotes are not part of the value.
- A double quote anywhere else in a field that is not quoted is an ordinary
  character, so `a"b` gives the field `a"b`. Spaces are never trimmed.
- What happens with other text between a closing quote and the next comma or
  line break is not specified.
- A quote that is never closed throws `CsvError`, a subclass of `Error`. Its
  property `line` is the number of the line where that quote opens, counted from
  1. Every line break before the quote counts, also one inside a quoted field.

**`rollup(rows, { by })`**

`rows` is an array of rows of strings, and the first one is the header. The header
holds the names `date`, `category` and `amount`, each once, in any order. Other
columns are ignored. `by` is `"category"` or `"month"`; when `by`, or the whole
second argument, is left out, it is `"category"`. The second argument, when
given, is always an object.

- The function returns an array of plain objects with exactly the properties
  `key` and `cents`, one object for each different key.
- For `"category"` the key is the category text as it is (it may be empty). For
  `"month"` the key is the month of the date, as `YYYY-MM`.
- Dates in the input are always valid `YYYY-MM-DD` dates; they need no check.
- The array is in ascending order of `key`, using the plain string order of `<`,
  so `"Z"` comes before `"a"`.
- `cents` is the total amount of the key in cents, as an exact integer number:
  `"0.10"` and `"0.20"` of one category give `30`. A total of zero is `0`, never
  `-0`, also for an amount such as `-0` or `-0.00`. Every amount and every
  running total of the input stay within `Number.MAX_SAFE_INTEGER` cents.
- An amount is one or more digits, with an optional `-` in front and an optional
  `.` followed by one or two digits. Leading zeros are allowed. Every other text
  is not an amount and throws `RangeError`: for example `""`, `".5"`, `"5."`,
  `"+5"`, `" 5"`, `"1.234"`, `"1,000"` and `"1e2"`.
- A data row that is too short to have a field for each of the three columns
  `date`, `category` and `amount` throws `RangeError`, whatever `by` is. Extra
  fields in a row are ignored.
- Any other value of `by` throws `RangeError`.
- `rows` without any row, or a header that lacks one of the three names, throws
  `RangeError`. A header with no data rows gives `[]`.
- The function does not change `rows`.
