---
title: The twins refusal tests find row 1 in the message by substring, so a refusal naming the wrong rows or too many would still pass
found: at the review of #1465, U1104, 2026-12-10.
issue: no
---

**The mechanism.** `_refused_by_the_twins_check` in
`tests/test_sync_twins.py` asserts that `ROW_ONE_CHANGED`, which ends in
"touches no track: 1", is in the refusal's message. A message naming row 12
alone, or rows 1 to 11, contains it too.

**Measured cost.** Maintainer facing: driven with `addition_violations` on
row 12 alone and on rows 1 to 11, both messages carry the substring. No
producer outside a test mutant.

**Closes when:** the check matches the violation line whole. Ledger only.
