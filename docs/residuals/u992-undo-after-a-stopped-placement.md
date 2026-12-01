---
title: A favourite undone on the phone after a swipe apply stopped past its placement is not named
found: at review round one of #1156, U992, 2026-12-01.
issue: no
---

**The mechanism.** `crate swipe apply` places the favourites first (`swipe/apply.py: _place`), then removes. When the removal refuses after the placement committed, the refusal names the placement's session (`_placed_then`) and says every answer still waits. If the favorite is then undone on the phone, the next run no longer plans it (the undo retracts it), so the track stays in All Favorites, its month and its genre Favorites, and no run names it or the session whose restore takes it out. A favourite undone while a pass runs is named (`Applied.unfavoured`); this is the stopped pass variant, the analogue of `undone_after_removal` for a placement.

**Measured cost.** Driven only with an injected refusal of the removal (round one's probe). The next `crate sync favorites` hearts a track the person undid, and nothing says so.

**Closes when:** the plan reads the swipe placement's session records, as `removed_by_swipe` reads a removal's, and names each placed row whose favorite is no longer waiting. Ledger only.
