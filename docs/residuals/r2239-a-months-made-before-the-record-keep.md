---
title: A favourites month Cratekit made before its making was recorded keeps every row it holds in swipe plan
found: at the round one review of #1185, R-2239, 2026-12-01.
issue: no
---

**The mechanism.** Since R-2239, `swipe/plan.py` counts a dated playlist beside All Favorites as Cratekit's only when a session record's `favorites_placed` names its row as made (`recorded_months`). A backfill, `favorites add` and a native landing always recorded that; `favorites split` and `organize mirror-edits` record it only from R-2239 on, and a month made by DJ_tools or before any record holds none. Each such month is read as a person's, so a favourite filed there answers `kept`, naming Cratekit's own month as a playlist of yours.

**Measured cost.** It errs on the keeping side: no row is removed that should stay, but a disliked favourite in such a month is never offered, and the screen names the month as yours. How many months of the real library carry no record was not measured.

**Closes when:** the months a library already holds can be proved Cratekit's, for example by a one time adoption a person approves, listing each unrecorded dated month beside All Favorites, or Phillip accepts the keeping. Ledger only: it removes nothing.
