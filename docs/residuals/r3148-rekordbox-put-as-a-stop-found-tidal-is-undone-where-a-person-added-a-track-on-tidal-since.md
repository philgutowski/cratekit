---
title: Where a sync pair skips a side after one that stopped, rekordbox put as the stopped sync found Tidal is still undone on both once a track a person added on Tidal since is in rekordbox too
found: at the fix round of #1970, R-3148, 2026-12-27.
issue: no
---

**The mechanism.** R-3148 reads "as the stop found Tidal", and what the moved track passed, only while our own moves can account for where Tidal stands (`pair_plan._moved_by_none`). An order the stop left says nothing of where a track added since was put, so with one of those on both sides a person may have moved it last, and only the two sides standing alike keeps rekordbox's order. A person who added it and moved nothing is held to have.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3148. Synced as 1, 2, 3, 4; 4 served with no title and put before 3 on Tidal, and rekordbox skipped; rekordbox put to 2, 1, 3, 4 and Tidal skipped; rekordbox put to 1, 3, 2, 4 and that sync stopped before a move; 5 added last on Tidal; rekordbox skipped, then Tidal skipped, which brings 5 to rekordbox; rekordbox put to 1, 2, 4, 3, 5; 4 read again: both sides end 1, 3, 2, 4, 5. With 5 not in rekordbox yet, the order stays. No track is lost.

**Closes when:** a track added on Tidal since the stop and never moved there is told from one that was. Ledger only: it takes a stop, two skipped syncs and an add, and it ends as it did before.
