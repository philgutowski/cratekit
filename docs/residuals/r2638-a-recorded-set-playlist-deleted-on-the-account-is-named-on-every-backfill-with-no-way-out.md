---
title: A recorded set playlist deleted on the account is named on every backfill with advice that cannot clear it
found: at the review of #1489, R-2638, 2026-12-11.
issue: no
---

**The mechanism.** Since R-2638 `export set`'s backfill reads the account
playlist of a recorded INSPIRATION set whose ledger holds no added or refused
track (`_left_empty` in `src/cratekit/export/set_cli.py`). When a person
deleted that playlist on the account, the read fails and the set is named
under `left for a later sitting` (`export-set-backfill-unread`), carrying the
adapter's own advice, "resume the job to retry this item". The ledger still
records the deleted playlist, so every later backfill names it again, and no
verb forgets a set playlist's record.

**Measured cost.** Driven at round two of the review with the real adapter's
404 translation: two backfills in a row named the set, exit 0, nothing written
and the other sets planned. A repeated line on the gate, nothing lost; the set
is filled only once a person runs `export set TRACKLIST --name` after clearing
the record by hand.

**Closes when:** a 404 on a recorded set playlist is told from an outage, and
the backfill then plans the set afresh (a new playlist, the stale record
replaced) or names the step that clears it. Ledger only: a repeated warning.
