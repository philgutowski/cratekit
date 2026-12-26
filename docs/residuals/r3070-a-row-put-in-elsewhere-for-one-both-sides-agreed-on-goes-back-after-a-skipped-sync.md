---
title: A row put in for another of its recording at a new place in rekordbox, where both sides had agreed on the old one's, goes where Tidal lists the track after a sync that skipped a side
found: at the review of R-3070, #1883, 2026-12-25.
issue: no
---

**The mechanism.** R-3070 keeps a place by what the last whole sync says was still owed (`pairs.Pair.owed`). Where the sides agreed then, nothing was, and a new row standing elsewhere since may be where a person put it or only where rekordbox put an imported file, last. The sync after one that skipped a side puts it where Tidal lists it, as on `main`. With no side skipped the first sync leaves it, and it stands from then on (R-3051).

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4; 4 served with no title, its row removed from the collection and imported again as 9, put first; one sync with a side skipped, and the next put rekordbox to 1, 2, 3, 9. Holding it instead undid Tidal's place for a file merely imported again, driven at the review.

**Closes when:** a new row a person placed is told from one rekordbox appended. Ledger only: nothing kept says which.
