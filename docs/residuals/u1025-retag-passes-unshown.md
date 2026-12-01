---
title: tag retag counts no file it passed over as set by hand, so its report says nothing of them
found: at review round one of #1244, U1025, 2026-12-01.
issue: no
---

**The mechanism.** `retag.select` passes over a marked coarse file with `set-by-hand`, but the verb never shows `Selection.passed`, so a run reports `"set-by-hand": 0` in its job summary for such a file; only a file marked after the job was queued, which `retag_one` leaves, is counted. Under the shipped taxonomy no marking verb can produce a marked coarse genre (`tag set` and the phone refuse a coarse word, `review-selection-invalid`), so the input arises only from a mark that outlived its genre, which this card's fix round closed for the account's unfile.

**Measured cost.** Six candidates were driven through the marking verbs and none produces the input; the report's silence is unmeasured beyond that.

**Closes when:** the retag plan shows its passed files with their reasons, or the input is shown unreachable by a test. Ledger only.
