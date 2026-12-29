---
title: Where a sync pair skips a side after one that stopped, rekordbox put as the stopped sync found Tidal is still undone on both where a person added a track on Tidal since
found: at the fix rounds of #1970, R-3148, 2026-12-27.
issue: no
---

**The mechanism.** R-3148 reads "as the stop found Tidal", and what the moved track passed, only while our own moves can account for where Tidal stands (`pair_plan._moved_by_none`). No order kept says where a track added since was put, so a person may have moved another past it last of all, and then only the two sides standing alike keeps rekordbox's order. A person who added it and moved nothing is held to have.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3148. Synced as 1, 2, 3, 4; 4 served with no title and put before 3 on Tidal, rekordbox put to 2, 1, 3, 4, and Tidal skipped by a sync from before R-3054; rekordbox put to 1, 3, 2, 4 and that sync stopped before a move; 5 added last on Tidal; rekordbox put to 1, 2, 4, 3 and Tidal skipped; 4 read again: both sides end 1, 3, 2, 4, 5, where with every track read they end 1, 2, 4, 5, 3. No track is lost.

**Closes when:** a track added on Tidal since the stop, with none moved there, is told from one moved past it. Ledger only: a stopped and a skipped sync have to come before it, and reading it the other way undoes an order made last on Tidal.
