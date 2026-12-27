import { test } from 'node:test';
import assert from 'node:assert';
import { parseCsv, CsvError } from '../csv.mjs';

const parses = (text, rows) => assert.deepStrictEqual(parseCsv(text), rows, JSON.stringify(text));

function unclosed(text, line) {
  assert.throws(() => parseCsv(text), (error) => {
    assert.ok(error instanceof CsvError);
    assert.ok(error instanceof Error);
    assert.strictEqual(error.line, line);
    return true;
  }, JSON.stringify(text));
}

test('fields and LF or CRLF row ends', () => {
  parses('a,b\nc,d', [['a', 'b'], ['c', 'd']]);
  parses('a,b\r\nc,d\r\n', [['a', 'b'], ['c', 'd']]);
});

test('a lone carriage return is ordinary', () => {
  parses('a\rb,c', [['a\rb', 'c']]);
  parses('a\r', [['a\r']]);
});

test('final line break and empty text', () => {
  parses('a\n', [['a']]);
  parses('', []);
});

test('empty lines and trailing comma', () => {
  parses('\n', [['']]);
  parses('a\n\n', [['a'], ['']]);
  parses('a\n\nb', [['a'], [''], ['b']]);
  parses('a,', [['a', '']]);
});

test('quoted fields', () => {
  parses('"a,b",c', [['a,b', 'c']]);
  parses('"a\nb",c\nd', [['a\nb', 'c'], ['d']]);
  parses('"a\r\nb"\r\n', [['a\r\nb']]);
  parses('"say ""hi""",x', [['say "hi"', 'x']]);
  parses('""\n', [['']]);
  parses('""""', [['"']]);
});

test('quotes inside unquoted fields and spaces are kept', () => {
  parses('a"b,c', [['a"b', 'c']]);
  parses(' "a" , b ', [[' "a" ', ' b ']]);
});

test('unclosed quote reports the line where it opens', () => {
  unclosed('"abc', 1);
  unclosed('a\nb,"c\nd\ne', 2);
  unclosed('a\r\nb\r\n"c', 3);
  unclosed('"x\ny",z\n"open\n', 3);
});
