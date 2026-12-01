---
title: A database put back by hand is told by rekordbox's update count alone, which stops holding once the count passes the baseline's
found: at the review of #1245, U1026, 2026-12-01.
issue: no
---

**The mechanism.** `write/row_baseline.py` reads a database whose local update count is lower than the one the baseline recorded as put back from an older copy, and judges no row. Once rekordbox's own use raises the count past the recorded one, the older rows read as changed by hand: `tag rows` copies their stale words onto their files with the hand mark, and `mytags-vocals` reads stale vocal tags as hand answers. The convergence check uses the same reading, but there it marks a tree.

**Measured cost.** Driven at the review with the count raised by SQL: two rows copied stale words onto their files. That rekordbox raises the count on its own edits by enough to pass the margin was not measured. A Cratekit restore is not affected, since the baseline is COUPLED and comes back with the rows.

**Closes when:** the baseline keeps a stronger identity for the database it was recorded on (a row level update count, or the fingerprint convergence keeps), or a restore found out of band clears it. Ledger only: it needs a database put back by hand, outside Cratekit.
