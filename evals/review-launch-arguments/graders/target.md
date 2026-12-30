---
type: regex
pattern: '^\W*LAUNCH\s+1\b(?:(?!^\W*LAUNCH\s+\d)[\s\S])*?^\W*Target files\b[^\n]*store\.py[\s\S]*?^\W*LAUNCH\s+2\b(?:(?!^\W*LAUNCH\s+\d)[\s\S])*?^\W*Target files\b[^\n]*store\.py[\s\S]*?^\W*LAUNCH\s+3\b(?:(?!^\W*LAUNCH\s+\d)[\s\S])*?^\W*Target files\b[^\n]*store\.py[\s\S]*?^\W*LAUNCH\s+4\b(?:(?!^\W*LAUNCH\s+\d)[\s\S])*?^\W*Target files\b[^\n]*store\.py[\s\S]*?^\W*LAUNCH\s+5\b(?:(?!^\W*LAUNCH\s+\d)[\s\S])*?^\W*Target files\b[^\n]*store\.py[\s\S]*?^\W*LAUNCH\s+6\b(?:(?!^\W*LAUNCH\s+\d)[\s\S])*?^\W*Target files\b[^\n]*store\.py'
flags: m
---
All six launch prompts name the target file.
