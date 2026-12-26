---
title: After a sync pair that stopped among its moves on Tidal and an order a person made there since, a sync that skips a side still says nothing of whose place a track Tidal lists with no title or artist stands in, and once it reads both sides are put in rekordbox's order
found: at the build of R-3079, #1896, 2026-12-25.
issue: yes
---

**The mechanism.** The moves a stopped write sent can carry an unread track past others, so where Tidal lists it since may be a place nobody gave it. R-3079 reads what the stop kept as owed only where it sent no move, so after one that did what is owed stays not known until a whole sync, and rekordbox's place is kept.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4; 1 served with no title, rekordbox put to 1, 2, 4, 3, the sync stopped at its first move; Tidal put to 1, 3, 2, 4 and then to 1, 4, 3, 2, each read until it settled; rekordbox put to 2, 4, 3, 1 and a sync skipped rekordbox. The next left rekordbox at 4, 3, 1, 2 and Tidal at 1, 4, 3, 2, and with 1 read again the one after put Tidal to 4, 3, 1, 2. No track is lost.

**Closes when:** a track whose place on Tidal a person set after such a stop, and not its half done moves, is known for one and followed, driven through `sync pair`. An issue: an order a person made on Tidal is undone and the pair said synced.
