---
title: After a sync pair that skipped a side with rekordbox's order still owed, a move on Tidal of a track it lists with no title or artist, rekordbox left as it was, is undone once the track reads
found: at the build of R-3054, #1870, 2026-12-24.
issue: yes
---

**The mechanism.** R-3054 counts such a move as a change of Tidal's order over an order made in rekordbox since, never over one the last sync left owed. After a sync that skipped a side while rekordbox's order led, with rekordbox as it was, that order still leads (`pair_merge.merge`), so the move is not taken, and the snapshot then moves with the sides apart on the track, which reads as a place rekordbox gave it. With no side skipped Tidal's later order leads. `test_a_place_rekordbox_gave_it_at_a_sync_that_skipped_rekordbox_is_owed_the_same` pins today's end. Not R-1404, R-1414 or R-1415, which are pairs whose Tidal order is never written.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4; 1 served with no title, rekordbox put to 2, 3, 4, 1 and rekordbox skipped at its gate; Tidal put to 2, 1, 3, 4. The next sync left rekordbox at 2, 3, 4, 1 and Tidal at 2, 1, 3, 4, and with 1 read again the one after put Tidal to 2, 3, 4, 1. No track is lost.

**Closes when:** a move made on Tidal after the skipped sync leads over the order that sync left owed, driven through `sync pair`, as it does for a track that reads. An issue: an order a person made on Tidal is undone and the pair said synced.
