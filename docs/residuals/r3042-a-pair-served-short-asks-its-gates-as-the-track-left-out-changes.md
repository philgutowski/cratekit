---
title: A sync pair served short asks its gates with nothing to write when the track Tidal leaves out is not the one it left out last
found: at review round one of R-3042, #1854, 2026-12-24.
issue: no
---

**The mechanism.** R-3042 keeps which tracks Tidal did not list beside the order a skipped sync left. Where Tidal leaves out another one next, what would be kept differs, so the pair is not settled and is recorded again, which asks its gates (`pair_screen._settled`).

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 1, 2, 3, 4, a side skipped with 3 withheld, then 4 withheld, then 3: each change asks the gates and says the pair synced with 0 added, where before it said no gate was asked. Nothing is written on either side. Whether Tidal changes which track it leaves out is not measured.

**Closes when:** what is kept of a track not listed is recorded without a gate where neither side is written. Ledger only: a gate more, no false order and no write.
