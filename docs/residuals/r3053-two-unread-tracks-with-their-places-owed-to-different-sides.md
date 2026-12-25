---
title: Where Tidal's order leads a sync pair and one of two tracks Tidal lists with no title or artist follows Tidal while the other keeps its place behind its rekordbox neighbour, rekordbox is put in an order neither side had, and once they read Tidal is put in it too
found: at the review of R-3053, #1869, 2026-12-24.
issue: yes
---

**The mechanism.** Where Tidal's order leads, an unread track's row either follows Tidal (R-3043, R-3053) or keeps its place behind its neighbour in rekordbox, because rekordbox's place for it is still owed. With one row of each kind the merge places one by Tidal and the other by a neighbour that has itself moved, so the finished order can be one that nobody made. Nothing says so at the gate beyond the rows that move.

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 1, 2, 3, 4 with 1 and 3 served with no title, rekordbox put to 1, 2, 4, 3, a whole sync, then 4 put to the head on Tidal (4, 1, 2, 3). The next sync wrote rekordbox 4, 3, 1, 2, and with both read again the one after wrote Tidal the same. This is so before R-3053 too. With the first sync skipping rekordbox the end is the same since R-3053, and was 1, 4, 3, 2 before it, which nobody had made either. No track is lost.

**Closes when:** a row whose place is still owed to rekordbox is placed so that the order written is the one Tidal has with that row alone moved, or the plan says which rows it could not place, driven through `sync pair` with two unread tracks. An issue: an order a person made on Tidal is undone and the pair said synced.
