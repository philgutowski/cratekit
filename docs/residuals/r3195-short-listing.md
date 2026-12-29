---
title: A row put in for another of its recording left in the collection, taken out of rekordbox while Tidal serves its playlist short, comes back for good
found: at the build of R-3195, #1994, 2026-12-28.
issue: no
---

**The mechanism.** A row put in for another is read as its track for which tracks each side held only off a list served whole (`pair_plan._stood_for`, called in `plan_pair`), since one withheld may be another release of the recording. Off a short one the track reads as one rekordbox never had, so the row it was put in for is added. The snapshot does not move, but that row stands in the playlist at the next whole list, so nothing says the track was taken off.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4; 9, of 4's recording, put in for 4 with 4 left in the collection, and synced; 9 taken out of rekordbox and Tidal counting one track more than it lists. The sync adds 4, and it stays once the list is whole. For a row never replaced both sides end 1, 2, 3. No track is lost, and taken out once more, 4 stays off.

**Closes when:** a sync off a short list adds no row for a track whose own row may have been taken out, driven through `sync pair`, and still takes nothing off. Ledger only: #1994 asks that a short listing is never read as a removal, and what comes back can be taken out again.
