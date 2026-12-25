---
title: A track taken off on Tidal and then out of rekordbox by a sync with Tidal skipped comes back to rekordbox over an old list
found: at the build of R-3067, #1881, 2026-12-25.
issue: no
---

**The mechanism.** With Tidal skipped no snapshot is recorded, and what the pair keeps as last left there (`Pair.left`) still
holds the track, so a list from before the removal is what is expected and is asked about no more. What was kept of the
add went with the row, so the track reads as added on Tidal. Keeping it was tried and is worse: a row taken out wrongly
then took the track off Tidal too.

**Measured cost.** Driven on fakes through `sync pair`: the row is back in rekordbox, the track not on Tidal, until taken off once more.

**Closes when:** a sync that takes such a row out says so in what the pair keeps as left. Ledger only: nothing is lost.
