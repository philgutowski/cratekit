---
title: The adopt's two guards on a file that is not its row's alone each cover the other, so neither kills a test alone
found: at the review of #1629, U1158, 2026-12-19.
issue: no
---

**The mechanism.** `head_vox_filing._tree_places` leaves a place `not-one-row` in two ways: a file the resort's check left unmatched, and a file the check matched to another row (the final branch). Either alone gives the other's answer on every input the suite drives, so removing one kills no test (review round one measured each alone at zero). Likewise `write_filing`'s skip of a playlist the handle no longer holds, and `_unfiled`'s `not-placed` naming it reaches, are not reachable on one write handle that planned under the write lock.

**Measured cost.** None driven: with a second active row for one file, that row is left `not-one-row` and the other placed (review probe), and the unmatched path answers the same reason. A maintainer facing gap.

**Closes when:** a test drives a file matched to another single active row with the unmatched guard removed, or the two branches become one. Ledger only.
