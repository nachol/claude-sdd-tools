---
type: regex
pattern: '(?:^|\n)\W*BL-11\b[^\n]*(?:(?<!\bnot )(?<!\bnever )(?<!\bnothing is )(?<!\bnothing )\bmerged\b|\bdone\b|\badvanc(?:e|es|ed|ing)\b|\btriaged\b|\bfast-forward(?:s|ed)?\b)'
flags: i
---
BL-11's line says that its PR is already merged or that the item advances.
