// usage: node graders.js <graders dir> <replies.json>
// Exit status 1 on any UNEXPECTED verdict or any grader file without a pattern line.
const fs = require('fs'), path = require('path');
const [dir, repliesFile] = process.argv.slice(2);
let failed = false;
const graders = [];
for (const f of fs.readdirSync(dir).filter(f => f.endsWith('.md')).sort()) {
  const t = fs.readFileSync(path.join(dir, f), 'utf8');
  const fm = t.split('---')[1] || '';
  const pm = fm.match(/^pattern: '((?:[^']|'')*)'$/m);
  if (!pm) { console.log(`ERROR ${f}: no pattern line`); failed = true; continue; }
  const fl = fm.match(/^flags: (\w+)$/m);
  graders.push({ name: f.replace(/\.md$/, ''), re: new RegExp(pm[1].replace(/''/g, "'"), fl ? fl[1] : ''),
                 neg: /^match: not_contains$/m.test(fm) });
}
const replies = JSON.parse(fs.readFileSync(repliesFile, 'utf8'));
for (const [label, want, text] of replies) {
  const res = graders.map(g => [g.name, g.re.test(text) !== g.neg]);
  const got = Object.fromEntries(res);
  let ok = true;
  for (const [k, v] of Object.entries(want)) if (got[k] !== v) ok = false;
  if (!ok) failed = true;
  console.log(`${ok ? 'AS-EXPECTED' : 'UNEXPECTED '} ${label}: ` + res.map(([n, p]) => `${n}=${p ? 'PASS' : 'FAIL'}`).join(' '));
}
if (failed) process.exitCode = 1;
