---
title: One of two releases of a row moved on Tidal does not count as a move there, so the place rekordbox gave the row stands
found: at the review of R-3114, #1932, 2026-12-26.
issue: no
---

**The mechanism.** `pair_plan._moved_since_whole` reads Tidal's order by row, each row where its first release is listed. The other release moving alone is not seen, while `pair_plan._unread_followed` compares every release.

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 1, 4, 2, 3, the row of 4 two releases that Tidal lists together; both served with no title, rekordbox put to 4, 1, 2, 3 and synced; the second release alone moved past 2 and 3 on Tidal, 5 added, one sync with rekordbox skipped, then every track reads: rekordbox ends 4, 1, 2, 3, 5, where whole syncs end 1, 4, 2, 3, 5.

**Closes when:** the two read a row of two releases alike. Ledger only: the release that places the row did not move, and the place kept is one a person gave.
