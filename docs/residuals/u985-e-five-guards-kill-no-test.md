---
title: Guards of the swipe answers that kill no test
found: at the review of #1149, U985, 2026-12-01.
issue: no
---

**The mechanism.** Mutated one at a time by the reviewer, `tests/test_swipe_verdicts.py` stayed green for: `_text` accepting any type but a boolean; `verdicts` counting `unresolved` over the rows shown; `record` reporting the batch size as `unresolved`; `Answer.content()` leaving out `location`; and leaving out `phone_time`. The two tests named for a torn write and for reaching rekordbox check less than their names say, though the behaviour held when the reviewer drove it for real (a writer killed in a transaction with the log torn; an audit hook over both verbs).

Round two mutated the undo fix one guard at a time and 16 of 24 survived: in `_undo_target` the `<=` made `<` and `undone_by IS NULL` dropped; in `_early_undo` each of its scoping clauses (phone, row, time bound, `retracts IS NULL`, the reason match, the spent check, the between check's phone, row and bounds) and its order; the genre value strip in `genres_named`; the `undone_by` key in `verdicts`. The code was driven right on each by the reviewer; only the tests are missing.

**Measured cost.** None driven: each is a test that would not notice a later change.

**Closes when:** a test pins each. Ledger only.
