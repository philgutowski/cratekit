---
title: Sift holds the heart on a favourite that a swipe up still fills in, a Pink row outside All Favorites or one with no month
found: at the review of #1351, U1063, 2026-12-03.
issue: no
---

**The mechanism.** The deal's `favorite` reads a favourite as `sync favorites`
does, Pink or a live member of All Favorites (`swipe/deal_cli.py`
`favourites`), while a swipe up plans nothing only for a row already in All
Favorites and filed in a dated playlist beside it (`favorites/add.py`
`plan_dated`). A Pink row outside All Favorites, or a row in All Favorites
with no month, shows the held heart and a swipe up still places it, add only,
at the gated apply.

**Measured cost.** Driven by the review on the swipe apply fixture: row 3, in
All Favorites with no month, deals held and plans a new month; a row made Pink
by hand deals held and plans All Favorites, its month and its genre's
Favorites. The write is the ordinary favourite placement the next `sync
favorites` would make anyway; GUIDE says so. The producer, a hand drag or a
Pink colour set in rekordbox, was not driven.

**Closes when:** the phone is told the difference, or Phillip decides the held
heart means fully placed. Ledger only: nothing is lost or written that a
person did not ask for.
