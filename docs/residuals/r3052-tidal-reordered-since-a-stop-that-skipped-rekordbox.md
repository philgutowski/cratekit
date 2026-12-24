---
title: Where Tidal was reordered after a stopped sync pair that skipped rekordbox, the row of a track Tidal lists with no title or artist stays where rekordbox had it, and once it reads both sides are put in rekordbox's order
found: at the build of R-3052, #1868, 2026-12-24.
issue: yes
---

**The mechanism.** R-3043 places such a row where no stop is unsettled, and R-3052 where a sync finishes a stopped order. Where a person moved a track that reads on Tidal since the stop, nothing is finished and Tidal's order leads as theirs, but neither rule is asked, so the row stays behind its neighbour in rekordbox (`plan_pair`, the branch that asks `_unread_followed` only with no stopped write). R-3053 is the same loss after a skipped sync, and R-3051 on a first sync, neither after a stop.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4; 1 served with no title, rekordbox put to 2, 1, 4, 3 with 5 added last, Tidal put to 1, 4, 3, 2, rekordbox skipped at its gate and the sync stopped at its add; then Tidal put to 1, 3, 4, 2, 5. The next left rekordbox at 3, 4, 2, 1, 5, and with 1 read again the one after put Tidal there too. No track is lost.

**Closes when:** a sync Tidal's order leads after such a stop places the row where Tidal lists it, unless rekordbox's place is still owed to Tidal, driven through `sync pair`. An issue: an order a person made on Tidal is undone and the pair said synced.
