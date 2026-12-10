---
title: The landing hands its hearted rows to the filing's reading, and the reading's root filter and namesake rule are untested
found: at the review of #1448, U1096, 2026-12-10.
issue: no
---

**The mechanism.** `land_native.native_planner` passes `hearted`, `hearted_targets` and `source_fills` to `filing.read`; the reading's genre branches are tested by `_genre_into` directly, so passing none of them through the planner kills no test. In `adopt.filing_rule._found` the filter on the tree's root, and in `_inserted` the rule that a membership is held only when every namesake playlist holds it (`not all` read as `not any`), each survive a mutation, since no fixture holds two folders or playlists of one name.

**Measured cost.** None to a library: a reading that misses a genre Favorites reads adds only, and the guarded writer's adds only mark then refuses and rolls back the genre half's commit, said as `landing-favorites-not-filed` (tested). The review drove an owned heart through the planner at `ff03a72f6` and it was counted; no suite holds that drive.

**Closes when:** a test lands a pass whose owned heart joins a gapped genre Favorites, and one files into a tree holding two namesake playlists. Ledger only.
