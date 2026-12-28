---
title: Where a skipped sync added a row last on Tidal that stands just before a track Tidal lists with no title or artist in rekordbox, a sync pair then stopped, and the next is served without that row, a later order on Tidal puts the row behind the track
found: at the read of R-3120, #1941, beside what landed since, 2026-12-28.
issue: no
---

**The mechanism.** R-3081 keeps such a row owed the place before the track it was put before, until Tidal has it. The order a stop owes rekordbox holds that row, ahead of the track, because the stop was still to give Tidal that place, and not because it followed Tidal there. R-3120 (`_says_owed` in `src/cratekit/sync/pair_plan.py`) reads every row of that order as one the stop followed Tidal for, so the row is no longer said to be owed.

**Measured cost.** Driven on fakes through `sync pair`, against the same tree without R-3120: a pair synced as 4, 3, 2, 1 with 1 served with no title; 6 put before 1 in rekordbox and rekordbox skipped; 7 put first in rekordbox, Tidal put to 3, 4, 2, 1, 6, rekordbox skipped and the sync stopped at its add; a sync that skips rekordbox and is served without 6; Tidal put to 3, 2, 4, 1, 6, 7. Both sides end 3, 2, 4, 1, 6, 7, where without R-3120, and with 1 read all along and the same moves made, they end 3, 2, 4, 6, 1, 7. The same where 6 itself loses its title and the next sync skips Tidal. With a list served whole after the stop both trees end alike, with 6 behind 1. Reached by scripts written to find it, and by none of some 2,000 random ones. No track is lost.

**Closes when:** a row a sync added last on Tidal, still owed the place before such a track, keeps it through a stop and a short list, driven through `sync pair`. Ledger only, by METHOD's rule of 2026-12-27 on song order findings.
