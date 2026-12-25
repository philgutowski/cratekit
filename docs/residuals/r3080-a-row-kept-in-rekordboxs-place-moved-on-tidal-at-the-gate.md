---
title: A track Tidal lists with no title or artist that a sync pair keeps in rekordbox's place, moved on Tidal while the plan waits at its gate, does not stop the write, and once it reads that move is undone
found: at the review of R-3080, #1897, 2026-12-25.
issue: no
---

**The mechanism.** The check before a write stops where a track the plan put where Tidal lists it has moved there since (`pair_check._unread_replaced`, R-3043). It asks nothing of one the plan kept in rekordbox's place, and the gate's digest holds no place of either, so a plan made after the move carries the same digest though its gate may name the track (R-3080). `test_one_moved_on_tidal_after_a_plan_that_did_not_place_it_is_not` holds this where rekordbox's order leads.

**Measured cost.** Driven on fakes through `sync pair` by the reviewer, the same on `main`: a pair with 3 and 4 served with no title and rekordbox put to 1, 3, 2, 4, then Tidal to 4, 2, 1, 3. With the plan at its gate Tidal went to 4, 3, 2, 1 and the gate was approved. Rekordbox was written 4, 2, 1, 3, and once both read Tidal was put to that too. No track is lost.

**Closes when:** a row kept in rekordbox's place that moved on Tidal after the plan stops the write as moved, where Tidal's order leads. Ledger only: the window is one open gate, and the guide says which moves stop a write.
