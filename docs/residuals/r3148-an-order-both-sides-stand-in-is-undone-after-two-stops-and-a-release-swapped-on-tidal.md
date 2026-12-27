---
title: After two stopped sync pairs, an order both sides stand in is undone once a track Tidal did not name reads, where Tidal swapped another track's release since
found: at the review of #1970, R-3148, 2026-12-27.
issue: no
---

**The mechanism.** Not traced. R-3148's questions are never asked there, so an earlier path of `pair_plan.plan_pair` answers, and with no release swapped the order stays.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3148. Synced as 1, 2, 3, 4; 3 served with no title and put before 2 on Tidal, and rekordbox skipped; rekordbox put to 2, 3, 1, 4 and Tidal skipped; rekordbox put to 4, 2, 3, 1 and that sync stopped at its second move, rekordbox skipped; rekordbox put to 2, 3, 1, 4 and the sync stopped at its first; Tidal serves another release of 1; Tidal skipped; rekordbox put to 3, 4, 2, 1, as Tidal stands; 3 read again: both sides end 2, 3, 4, 1. With one stop the order stays. No track is lost.

**Closes when:** the path that answers there is found and driven through `sync pair`. Ledger only: it takes two stops and a swapped release beside a track not named.
