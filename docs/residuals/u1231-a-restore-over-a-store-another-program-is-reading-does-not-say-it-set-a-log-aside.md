---
title: A restore of the mirror over a store another program is reading sets its log aside without saying so
found: at the review of #2013, U1231, 2026-12-29.
issue: no
---

**The mechanism.** `fold_target` folds each store's log into it before
`crate restore run --include-mirror` copies the mirror over the target. While
another connection is inside a read, the log cannot be folded, so it is renamed
aside, and the restore reports success without naming it.

**Measured cost.** Driven with a reader made by hand: until that reader closed,
opening the store raised `disk I/O error`; after it, every answer read back. No
program of ours was found holding a read that long, and an open idle store folds
cleanly.

**Closes when:** the restore names each log it set aside, or refuses while a store
is being read. Ledger only.
