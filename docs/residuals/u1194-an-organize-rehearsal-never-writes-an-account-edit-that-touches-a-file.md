---
title: An organize rehearsal plans an account edit again on the copy and writes none of it unless it is a peak move alone
found: at the build of #1696, U1194, 2026-12-22, by the card's own design.
issue: no
---

**The mechanism.** `_rehearsed` in `src/cratekit/organize/mirror_edits.py`
writes the step on the copy only when every change is a peak move. Any other
edit (another genre, a favourite, an INBOX batch joined) may write its track's
file ahead of its row, and a rehearsal writes no file, so its plan is compared
on the copy and its write is not made. The rehearsal's screen, its record and
the live gate each name the step under `not written by a rehearsal`.

**Measured cost.** The gate reads `equal` over a step whose rows were never
written on a copy. A refusal of the guarded commit in that step is met first by
the live run, which rolls back and refuses the step alone. No account edit
plans a peak move today, so the step is never written by a rehearsal.

**Closes when:** the step's file half can be redirected to copies of the files
it tags, so the whole step is written there. Ledger only.
