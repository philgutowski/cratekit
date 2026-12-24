---
title: A track Tidal lists with no title or artist, moved on Tidal while a sync pair plan led by rekordbox's order waits at its gate, loses that move once it reads
found: at the build of R-3054, #1870, 2026-12-24.
issue: yes
---

**The mechanism.** A write is refused as moved where a track the plan placed in rekordbox stands elsewhere on Tidal (`pair_check._unread_replaced`, R-3043). Where rekordbox's order leads the plan places none, so a move of one made since the plan is not seen, though a plan made after it would let Tidal's order lead (R-3054). The write goes ahead and the snapshot records the order it left. `test_one_moved_on_tidal_after_a_plan_that_did_not_place_it_is_not` pins that nothing is refused.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4; 1 served with no title, rekordbox put to 4, 3, 2, 1 and the plan shown; Tidal put to 2, 1, 3, 4, then both gates approved. The sync left rekordbox at 4, 3, 2, 1 and Tidal at 1, 4, 3, 2, and with 1 read again the next put Tidal to 4, 3, 2, 1. No track is lost.

**Closes when:** the check before the write refuses as moved where a track with a row in the pair that does not read was moved on Tidal since the plan, driven through `sync pair`. An issue: an order a person made on Tidal is undone and the pair said synced.
