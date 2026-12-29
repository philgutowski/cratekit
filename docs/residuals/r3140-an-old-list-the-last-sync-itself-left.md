---
title: A pair left out over an old list is said to have been served other tracks than its last sync left where the list is exactly the one that sync left
found: at the build of R-3140, #1965, 2026-12-27.
issue: no
---

**The mechanism.** A pair that lacks a track an earlier sync put on Tidal has its list read again at the plan (R-3067),
whatever the last sync left. Where a later sync ran with that track already taken off, a list served from then is the one
that later sync left, and the sentence for a pair left out still ends `other than that sync left`.

**Measured cost.** Driven on fakes through `sync pair`: 6 put on Tidal by a sync that skipped rekordbox and taken off there, 5
put there seven hours later by another, then 7 and 6 added on Tidal seven hours after that, the list 1, 2 and 5 served.
The pair is left out, as it must be, and the step is right, but the message says the 3 tracks are `other than that sync left`
where they are the ones it left. It said so before R-3140 as well.

**Closes when:** the sentence compares the list with what the last sync left before saying it differs. Ledger only: the pair,
the hours and the step are right.
