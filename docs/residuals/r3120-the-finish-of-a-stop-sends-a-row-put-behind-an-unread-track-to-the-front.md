---
title: Where a sync pair finishes a stopped order and only a track Tidal lists with no title or artist was moved on Tidal since, the row that stop was adding behind it in rekordbox goes to the front on both sides
found: at the review of R-3120, #1941, 2026-12-26.
issue: yes
---

**The mechanism.** The track that moved does not read, so the account reads as standing where the stop left it and the stopped order is finished. The unread track goes where Tidal lists it now, and the row the stop added, put just behind it in rekordbox, is left with nothing readable before it, so it goes first. R-3107 is another fault of the same finish, of two such tracks, and R-3121 one of a stop that wrote rekordbox.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main` before R-3120: a pair synced as 1, 2, 3, 4; 3 served with no title, 5 put first in rekordbox, Tidal put to 3, 1, 2, 4, rekordbox skipped and the sync stopped at its add; Tidal put to 3, 4, 1, 2, 5 and a whole sync, both sides so; 6 put behind 3 in rekordbox, rekordbox skipped and the sync stopped at its add; Tidal, which holds 3, 4, 1, 2, 5, 6, put to 4, 3, 1, 2, 5, 6. Both sides end 6, 4, 3, 1, 2, 5, an order nobody made. With 3 read all along they end 4, 3, 1, 2, 5, 6. A sync that skipped rekordbox in place of the whole one ends the same. No track is lost.

**Closes when:** a row added behind such a track is placed beside it, or where Tidal lists it, at the finish of a stop, driven through `sync pair`. An issue: both sides are put in an order nobody made and the pair said synced.
