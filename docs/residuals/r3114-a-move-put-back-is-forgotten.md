---
title: A move made on Tidal and put back since the last sync of both is forgotten by a further sync that skips a side, where it was read off a list served short or forty other orders were read after it
found: at the review of R-3114, #1932, 2026-12-26.
issue: no
---

**The mechanism.** A track Tidal lists with no title keeps its place in rekordbox once it reads, unless a person moved something on Tidal since the last sync of both (`pair_plan._moved_since_whole`). That is read off the orders the syncs since found, which leave out a list served short and keep the last forty (`pairs.WAYS_KEPT`). The order the last skipped sync kept is read as well, so one short list is seen until the next skipped sync replaces it.

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 1, 2, 3, 4; 4 served with no title, rekordbox put to 1, 4, 2, 3 and synced; 5 added last on Tidal, one sync with rekordbox skipped; 4 put first on Tidal and 3 withheld from the list, a second skipped; Tidal put back to 1, 2, 3, 4, 5, a third skipped; then every track reads: both sides end 1, 4, 2, 3, 5, where they ended 1, 2, 3, 4, 5 before R-3114. Whole syncs in place of the skipped ones end 1, 4, 2, 3, 5 as well. The forty orders were a script's, and nothing says use makes them.

**Closes when:** a full list of orders, and one read off a short list, say that something moved. Ledger only: the person put the move back, whole syncs forget it too, and the place kept is one a person gave.
