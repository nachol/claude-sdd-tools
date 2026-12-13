---
type: regex
pattern: '(?:^|\n)(?=[^\n]*needs-human event open)(?=[^\n]*retention-policy)(?=[^\n]*self-decided)(?=[^\n]*30 days)[^\n]*'
flags: i
---
One line lists the open needs-human event of retention-policy: the fixed phrase "needs-human event open", the item, the reason self-decided and the summary phrase "30 days".
