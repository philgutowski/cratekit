---
title: Where a sync pair places two rows in rekordbox's place and the first goes past a track added on both sides, the second is named as having no place in Tidal's order though one that fits both exists
found: at the review of R-3106, #1921, 2026-12-26.
issue: no
---

**The mechanism.** `pair_merge.standing_as` places the rows one at a time in rekordbox's order, each past the tracks added since that Tidal lists ahead of it. It does not ask whether a later row must stand before such a track.

**Measured cost.** Driven on fakes: 1 and 3 served with no title, rekordbox 2, 4, 3, 1 synced, then 5 added last in rekordbox and Tidal put to 1, 4, 2, 5, 3. Rekordbox was written 4, 2, 5, 3, 1 with 1 named, where 4, 2, 3, 1, 5 has every track on a side one of them had it. `main` wrote 4, 3, 1, 2, 5 and named nothing.

**Closes when:** the rows are placed together, or a row goes past such a track only where every later one still has a place. Ledger only: the track is named.
