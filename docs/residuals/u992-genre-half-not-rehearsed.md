---
title: The swipe apply rehearsal places the favourites and removes the rows, but never adds the genre Favorites
found: at the build of #1156, U992, 2026-12-01.
issue: no
---

**The mechanism.** `swipe/apply.py: _rehearse_in` applies the favourites' placement (`backfill.apply`) and the removal to the scratch area's copy. The genre half, `genre_favorites.refresh_additive`, runs only on the live library, after the pass's write handle closes (`swipe/apply.py: genre_half`), through a write handle of its own, as `crate favorites add` and an adoption run it. Its adds are predicted on the read handle and digested (`favorites/add.py: predict_genre`), so the gate shows them, but they are not rehearsed.

**Measured cost.** Not driven to a failure. The genre half adds only, and a refusal there is a skip said with its reason (`swipe-apply-genre-skipped`), the placement standing, so `crate favorites refresh` adds what is owed. The conservative call was to run it as the two existing callers run it rather than open a second handle inside the rehearsal.

**Closes when:** the rehearsal runs the genre half on the area's copy too, or the genre adds move into the pass's own handle. Ledger only.
