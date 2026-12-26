---
title: After a sync pair stopped and the next stopped too while finishing it, or finished it with a side skipped, a later sync that skips a side says nothing of whose place a track Tidal lists with no title or artist stands in, and once it reads both sides are put in rekordbox's order
found: at the review of R-3079, #1896, 2026-12-25.
issue: yes
---

**The mechanism.** A plan that finishes a stopped order judges no unread track (R-3043, R-3052), so what it keeps, stopping again or skipping a side, does not say what is owed. R-3079 reads what the last stop or a sync since kept, and what is not known stays not known, so every sync until a whole one says nothing.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4; 1 served with no title, rekordbox put to 1, 2, 4, 3, the sync stopped before its first move and stopped the same way again; then rekordbox put to 2, 4, 3, 1, Tidal to 1, 4, 3, 2, and a sync skipped rekordbox. The next left rekordbox at 4, 3, 1, 2 and Tidal at 1, 4, 3, 2, and with 1 read again the one after put Tidal to 4, 3, 1, 2. The same with the second stop replaced by a sync that skipped rekordbox and finished the order. Continuing the stopped run by its id is not affected. No track is lost.

**Closes when:** a sync finishing a stopped order that sent no move says again what was owed before it, driven through `sync pair`. An issue: an order a person made on Tidal is undone and the pair said synced, after a plain second try.
