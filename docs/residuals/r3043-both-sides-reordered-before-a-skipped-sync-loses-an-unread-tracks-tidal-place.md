---
title: After a sync pair that skipped a side with rekordbox's order changed since the snapshot, a track Tidal lists with no title or artist keeps rekordbox's place though Tidal's order led, and once it reads both sides are put in rekordbox's order
found: at the review of R-3043, #1855, 2026-12-24.
issue: yes
---

**The mechanism.** The order a skipped sync keeps (R-3038) says how each side stood and which led, never whose place an unread track stands in where the two differ on it. A place rekordbox gave it, still owed to Tidal, must not be undone, so where rekordbox's order had changed by then R-3043 takes every such difference for one, and the row stays where it is (`_unread_followed`). Where Tidal's order led both sides' changes, the place was Tidal's. The same reading takes a move made on Tidal of one unread track, while rekordbox led, for rekordbox's place.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4; 1 served with no title, rekordbox put to 2, 4, 3, 1 and Tidal to 1, 4, 3, 2, the sync skipped rekordbox. The next left rekordbox at 4, 3, 1, 2 and Tidal at 1, 4, 3, 2, and with 1 read again the one after put Tidal to 4, 3, 1, 2. Two unread tracks, worse than `main`: 1 and 2 served with no title, rekordbox put to 1, 2, 4, 3 and skipped, Tidal to 1, 4, 3, 2, synced, then to 4, 1, 3, 2, synced, and read again: both sides ended 4, 1, 2, 3, where `main` ended 4, 1, 3, 2. No track is lost.

**Closes when:** the kept order says which unread tracks rekordbox's place is still owed for, and each write after says it again, driven through `sync pair`. An issue: an order a person made on Tidal is undone and the pair said synced.
