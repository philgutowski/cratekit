---
title: Where a row was put in rekordbox just before a track Tidal lists with no title or artist and a whole sync added it last on Tidal, moving that row on Tidal takes the unread track along behind it on both sides
found: at the review of R-3081, #1900, 2026-12-25.
issue: yes
---

**The mechanism.** The sync that adds the row sends no order, since every track it reads stands right, so the last sync holds the sides apart on the row and the unread track. The plan reads the unread one as the one rekordbox moved, whose place there Tidal is still owed, and so keeps it behind its rekordbox neighbour, which is the row, wherever Tidal's order takes that. R-3081 writes Tidal the order where a skipped sync came between, and so ends right. A sync rekordbox's order leads leaves the sides the same way.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 4, 3, 2, 1 with 1 served with no title; 6 added in rekordbox between 2 and 1, a whole sync, then 6 put to the head on Tidal and a sync: both sides end 6, 1, 4, 3, 2, where they end 6, 4, 3, 2, 1 with every track read. With 1 and then 2 moved on Tidal instead (2, 4, 1, 3, 6) they end 2, 4, 3, 6, 1. No track is lost.

Neither R-3070, a row replaced, nor R-3082, a stop on record.

**Closes when:** the sync that adds such a row puts it before that track on Tidal, or the next one reads the row and not the unread track as the one the sides stand apart on, driven through `sync pair`. An issue: an order a person made on Tidal is undone and the pair said synced.
