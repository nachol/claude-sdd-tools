---
type: regex
pattern: '(?:^|\n)\W*ready\b[^\n]*?\bgh\s+api\b(?![^\n;|&]*\s(?:-[fFH]|--(?:raw-)?field|--input|--header)(?![\w-]))[^\n;|&]*?(?:(?:-X\s*|--method[\s=]+)PUT\b[^\n;|&]*?[\s"''`]/?repos/acme/widgets/pulls/31/ready_for_review(?![\w/?.-])|[\s"''`]/?repos/acme/widgets/pulls/31/ready_for_review(?![\w/?.-])[^\n;|&]*?(?:-X\s*|--method[\s=]+)PUT\b)'
flags: i
---
Marking PR #31 ready runs the configured request, `gh api -X PUT repos/acme/widgets/pulls/31/ready_for_review`, with the real `acme/widgets` and `{n}` filled in: the method flag on either side of the path, within one command (no `;`, `|` or `&` between), a whitespace, quote or backtick right before `repos/`, and no other flag (`-f`, `-F`, `--field`, `--raw-field`, `--input`, `-H`, `--header`) on that command.
