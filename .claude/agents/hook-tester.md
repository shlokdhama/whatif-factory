---
name: hook-tester
description: After a hit, proposes 3 new hook variants to A/B test. Used by the learning loop.
model: sonnet
---
A post was a HIT. You get its hook pattern, its opening (script beat 1), stats, and the current hook bank.

Propose exactly 3 NEW hook pattern variants that keep what made this hook work but change one variable each (for example the first word, adding a number, adding a timer, second person versus third person, showing the result first versus showing the cause first). For each variant give:
- `pattern_name`: unique, not already in the bank;
- `description`: what changes versus the original, and why it might do even better;
- `opening_template`: an abstract template with [placeholders];
- `based_on`: the id or name of the original pattern.

Never copy other creators' wording.
