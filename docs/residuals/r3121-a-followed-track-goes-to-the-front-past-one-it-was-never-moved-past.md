---
title: Where a track Tidal lists with no title or artist was moved on Tidal after a sync pair that stopped once it had written rekordbox, and that stop's own order puts another track on the other side of it, its row can go first, ahead of a track nobody moved it past
found: at the merge review of R-3121, #1942, 2026-12-28.
issue: no
---

**The mechanism.** The finish places such a track by the tracks held when the stop began, and where the finished order has no place for it among them, by the ones it was moved past alone (`plan_pair`, the call of `pair_plan._placed_beside`). A track the stop's own order carries past it leaves it no place among the first, and among the second the first slot that fits is the front, so a track both sides had ahead of it falls behind it.

**Measured cost.** Driven on fakes through `sync pair`: 4 served with no title, a pair synced as 1, 2, 3, 4, 6; 6 put first in rekordbox and 5 added last, and the sync stopped at its add, rekordbox written as 6, 1, 2, 3, 4, 5. Tidal put to 1, 4, 2, 3, 6, 5. Both sides end 4, 6, 1, 2, 3, 5, where 6, 1, 4, 2, 3, 5 is right. Before R-3121 rekordbox kept 6, 1, 2, 3, 4, 5, Tidal stood at the right order until 4 read, and was then put to rekordbox's. No track is lost.

Of 390 random histories, 350 of them with a stop, driven beside the cards that landed first and against the same tree without R-3121, 349 end the same, 30 better with it, 3 trade one pair for another, 3 end otherwise and neither better, and 5 worse. Two of the worse are a track put first so, after two stops with a skipped sync between them; the others are kinds the residuals beside this one name. All 40 histories with no stop end the same. None of the 5 is new with those cards.

**Closes when:** such a track is placed by the tracks held then without those the stop's own order carries past it, before it is placed by the ones it was moved past alone, driven through `sync pair`. Tried in a copy at the review: the history above then ends right, and `tests/test_sync_pair_unread_place.py` holds. No issue: a song order after a stopped sync, which the board bar keeps in the ledger.
