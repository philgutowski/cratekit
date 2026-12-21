---
title: A rerun of export set takes a sibling release of one recording once the release it added has left the search
found: at the review of #1650, U1163, 2026-12-21.
issue: no
---

**The mechanism.** `match_rows` hands `sole_exact` the set's recorded adds as
`prefer`, so a rerun keeps the release of one recording it took before. The
ledger records added ids, not which row added them, so when the provider stops
serving that release, the rerun groups the releases still served and takes
the earliest of them, a second copy of the recording on the playlist.

**Measured cost.** Driven on fakes by the round one review: run one added
release 200 of 200 and 300; run two, served 300 and 400 with 200 withdrawn,
added 300, leaving both on the playlist. A withdrawn release was only faked.
A one release form of this, a track's id changing, predates the unit.

**Closes when:** the ledger records the row each add was made for, and a row
whose recorded add the search no longer lists refuses rather than takes a
sibling. Ledger only.
