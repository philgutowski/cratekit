---
title: crate audit titles notes near-head on a plain title ending in a key and a number, and misses a head written with en dashes or a key only head
found: at review rounds one and two of #1219, U1017, 2026-12-01.
issue: no
---

**The mechanism.** `analysis/title_audit.py`, `near_head`, asks the naming engine's parser at every position of a title with a body after it. So `Boeing 747B-8` (read as `7B-8`) and `Catch 2B-22` carry the note, while a head written with en dashes in place of its hyphens and `08A - Alpha` do not. The note is only a hint on a listed `no-head` row; the row's kind is right either way.

**Measured cost.** Driven over 26 titles at review round one and 11 at round two, on the head that merged; no live count.

**Closes when:** the attended title sweep reports the note's live hits and misses, and the rule is narrowed to what it finds. Ledger only.
