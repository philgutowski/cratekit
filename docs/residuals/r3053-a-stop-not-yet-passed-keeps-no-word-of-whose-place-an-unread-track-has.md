---
title: After a stopped sync pair whose order a later sync that skipped a side has passed, a track Tidal lists with no title or artist still keeps rekordbox's place though Tidal's order led that sync, and once it reads both sides are put in rekordbox's order
found: at the review of R-3053, #1869, 2026-12-24.
issue: yes
---

**The mechanism.** R-3053 has the order a skipped sync keeps say whose place each row stands in, and says nothing where a stopped write is on record, since a plan beside one places no such row (R-3043, R-3052). A stop stays on record until a whole sync passes it, so a skipped sync that took another order than the stopped one, and was finishing nothing, says nothing either (`rekordbox_owed` stays None in `plan_pair`), and the next sync judges by how the sides stood, as before R-3053.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4; 1 served with no title, rekordbox put to 1, 2, 4, 3, the sync stopped before its first move with rekordbox skipped; then rekordbox put to 2, 4, 3, 1 and Tidal to 1, 4, 3, 2, and a sync skipped rekordbox. The next left rekordbox at 4, 3, 1, 2 and Tidal at 1, 4, 3, 2, and with 1 read again the one after put Tidal to 4, 3, 1, 2. No track is lost.

**Closes when:** a sync that skips a side and finishes no stopped order says what is owed though a stop is on record, driven through `sync pair`. An issue: an order a person made on Tidal is undone and the pair said synced. Not the finish of a stop that skipped rekordbox (R-3052).
