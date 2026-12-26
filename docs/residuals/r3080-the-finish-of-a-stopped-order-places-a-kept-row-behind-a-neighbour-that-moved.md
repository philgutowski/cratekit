---
title: Where a sync pair finishes a stopped order that Tidal's order led, and one track Tidal lists with no title or artist is placed by that order while another keeps rekordbox's place, the second goes behind a neighbour that has itself moved, and once they read Tidal is put in that order too
found: at the merge of R-3080 with R-3052, #1897, 2026-12-26.
issue: yes
---

**The mechanism.** R-3052 has the finish of a stop that skipped rekordbox place such a row where the stopped order has it (`pair_plan._finish_followed`), and one owed its place in rekordbox stays behind the row before it. R-3080 places the second by every track it stands beside (`pair_merge.standing_as`), but not while a stopped order is finished, so there the neighbour rule still holds and the gate names nothing.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4 with 1 and 3 served with no title, rekordbox put to 1, 2, 4, 3, a whole sync; then 5 added in rekordbox between 4 and 3, Tidal put to 4, 1, 2, 3, and a sync that skipped rekordbox stopped at its add. Both sides had 3 after 1, 2 and 4. The next sync wrote rekordbox 4, 5, 3, 1, 2, and with both read again the one after wrote Tidal the same. No track is lost.

**Closes when:** the finish of a stopped order places such a row as `pair_merge.standing_as` does, or names it at the gate, driven through `sync pair`. `tests/test_sync_pair_unread_place.py` holds two orders of a finish as they are now, which that changes. An issue: an order a person made on Tidal is undone and the pair said synced.
