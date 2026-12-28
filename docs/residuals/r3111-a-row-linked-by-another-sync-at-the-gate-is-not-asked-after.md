---
title: A track Tidal lists with no title or artist, whose row another sync of the pair linked while a sync pair plan led by rekordbox's order waited at its gate, loses a move made on Tidal after that
found: at the review of R-3111, #1929, 2026-12-28.
issue: no
---

**The mechanism.** The check asks only of the tracks the held plan knew a row for (`pair_model.UnreadMove`), though it reads the pair as recorded now. A row another sync linked while the gate waited, or a release Tidal put in for another, is not among them, so a move of its track is not seen. A second release linked so can also be counted where a plan would not, and stops the write once for nothing.

**Measured cost.** Driven on fakes through `sync pair` by the reviewer, the same on `main`: 1 and 5 served with no title, 5 just added in rekordbox, which stands at 2, 3, 4, 1, 5, and the plan shown; another sync runs whole; Tidal put to 5, 1, 2, 3, 4; the old gate approved. Both sides end 2, 3, 4, 1, 5 once both read, where a new plan has them end 5, 1, 2, 3, 4. The same with a sync between that skipped Tidal. One random history stopped for nothing, at the cost of one more run. Of 400 of the author's random histories, two met it, each with an untitled track's row put in for another before the plan. No track is lost.

**Closes when:** the check reads which tracks have a row from the pair as recorded then, as a plan does, driven through `sync pair`. Ledger only, by METHOD's rule on song order findings: an untitled track and a second sync at the gate come before it.
