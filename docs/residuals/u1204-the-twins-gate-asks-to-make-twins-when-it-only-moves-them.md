---
title: The twins' gate asks to make and pair twins when its plan only moves them
found: at the review of #1737, U1204, 2026-12-22.
issue: no
---

**The mechanism.** The prompt of `sync.twins.approve` is one fixed sentence in
`cli/registry_later.py`, "Make these twins and their folders in rekordbox, and
pair each with its account playlist?". A plan of moves alone, which U1133
allowed and `crate sync twins --moves` always shows, makes no twin and pairs
nothing. The screen's own `moves`, `folders to make` and `not moved` lines are
right, and the digest binds them.

**Measured cost.** Driven on a fixture library: the question reads wrong over
a correct screen, and nothing is written that the screen does not name.
Changing it in U1204 would have changed the screen of an installation that
maps no folder, which that card forbids. R-2669 names the same gate for another
reason, an offer that outlives its playlist, and is not this.

**Closes when:** the prompt covers both plans, or a gate's question can be
chosen by its plan. Ledger only.
