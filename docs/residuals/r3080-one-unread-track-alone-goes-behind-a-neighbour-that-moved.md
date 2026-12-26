---
title: Where Tidal's order leads a sync pair and the only track Tidal lists with no title or artist, or every one of them, keeps its place in rekordbox, it goes behind a neighbour that has itself moved, on a side of others neither side had it on, and once it reads Tidal is put in that order too
found: building R-3080, #1897, 2026-12-25.
issue: yes
---

**The mechanism.** R-3080 places a row that keeps rekordbox's place by every track it stands beside there, only where another such row follows Tidal, since its card left one unread track, and two that keep their places alike, as they were. `pair_merge.placed` still puts those behind the row before them in rekordbox, which Tidal's order may have moved. Nothing at the gate names them.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4 with 3 alone served with no title, rekordbox put to 1, 2, 4, 3, a whole sync, then 4 put to the head on Tidal (4, 1, 2, 3). Both sides had 3 last, and the next sync wrote rekordbox 4, 3, 1, 2; with 3 read again the one after wrote Tidal the same. With 1 and 3 so served, rekordbox put to 3, 1, 2, 4 at a sync that skipped rekordbox, and the same move on Tidal, rekordbox ended 3, 1, 4, 2, then Tidal too. No track is lost.

**Closes when:** a row kept in rekordbox's place is put by `pair_merge.standing_as`, or named at the gate, whether or not another follows Tidal, driven through `sync pair`. `tests/test_sync_pair_two_unread.py` and `tests/test_sync_pair_unread_place.py` hold several orders as they are now, which that changes. An issue: an order a person made on Tidal is undone and the pair said synced.
