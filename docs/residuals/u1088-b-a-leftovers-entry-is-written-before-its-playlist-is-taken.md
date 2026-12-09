---
title: A mark writes a playlist's leftovers before its taken entry, so a record write that fails between them leaves entries for a playlist not taken
found: at the review of #1426, U1088, 2026-12-09.
issue: no
---

**The mechanism.** `apply_pass` in `src/cratekit/sync/mark_cli.py` writes each
playlist's leftovers (`log.settle`) inside `take`, before `record.take`, so a
playlist is never taken over tracks the log does not name. If `record.take`
then fails, the failure names what was taken, and the log holds entries for a
playlist that was not.

**Measured cost.** Not driven: no producer of a `record.take` failure after a
successful log write under the same lock directory was found. The stray
entries show in `crate sync leftovers` until the playlist's next mark, which
replaces them, or an unmark.

**Closes when:** the two writes are one, or a failed take drops the entries it
just wrote. Ledger only.
