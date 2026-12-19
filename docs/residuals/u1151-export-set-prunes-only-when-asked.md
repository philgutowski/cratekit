---
title: export set takes tracks off a corrected set only with --prune; whether a plain rerun should is Phillip's call
found: at the build of #1608, U1151, 2026-12-19.
issue: no
---

**The mechanism.** The brief let the builder choose between a `--keep-extra`
opt out and an opt in. The build made removals the opt in, `--prune`, so a
plain `crate export set TRACKLIST` rerun stays the add only run it was, byte
for byte, and `intake set`'s own gate and the backfill never prune. A plain
rerun's screen says how many tracks a prune would weigh.

**Measured cost.** None driven: the goal's rerun works with one more flag, and
the screen names it. Taken conservatively, as the standing instruction says,
since a default that removes would change a verb every existing script runs as
add only.

**Closes when:** Phillip answers whether a plain rerun should prune by default.
If he says yes, the flag's sense turns round to `--keep-extra` and `intake set`
stays add only. Ledger only.
