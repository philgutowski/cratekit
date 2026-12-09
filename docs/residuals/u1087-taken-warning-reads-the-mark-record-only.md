---
title: setbuild --from-sets warns about a taken pairing playlist only from the mark record, not sync's cursor or an open job
found: at the review of #1423, U1087, 2026-12-09.
issue: no
---

**The mechanism.** `from_sets._taken_warnings` warns that tracks a rerun adds to a reused pairing playlist will not download only when `sync.playlists.taken_ids` holds the playlist. Sync also leaves a playlist out when its cursor records a succeeded job for it (`recorded`), or while a job is open (`in-flight`), and the gap between a job's success and its mark is the same shape.

**Measured cost.** Driven at the review: a succeeded playlist job reconciled into the cursor, then a rerun adding one track; the gate showed `add 1` with no warning while `exclusion()` answered `recorded`. Whether that track is then lost, or reaches the library through `sync pair`'s twin hold, was not driven.

**Closes when:** the warning reads every reason sync's `exclusion` would give for the playlist, or a rerun's additions are proven to download by another path. Ledger only: the write is made and named; what is unmeasured is whether a later pass downloads it.
