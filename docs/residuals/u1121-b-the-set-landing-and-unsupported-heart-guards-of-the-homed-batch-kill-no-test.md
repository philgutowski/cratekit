---
title: The set landing guards of U1121's homed batch, and its unsupported heart clause in the name swap, kill no test
found: at the review of #1524, U1121, 2026-12-12.
issue: no
---

**The mechanism.** Three guards survive a mutation in the review's driver and
in the unit's own table: `homed = () if set_plan is not None else ...` in
`native_plan.plan_rows`, which keeps a set landing's batch whole (U135); the
set half of `apply_rows`'s batch write, `plan.set_playlist is not None and not
accounts`, with `_record_landing_commit`'s `elif plan.set_playlist is None`;
and the `str(item.target) in writable and` clause of the name swap in
`plan_rows`, which keeps `Favorites` in the name of a batch holding an
unplaced heart left in staging (a held sample rate, U1077).

**Measured cost.** None driven. No fixture lands a set with hearts or a label
plan beside it, so whether that input can be produced is unmeasured. The
unsupported heart case changes only the batch's name.

**Closes when:** a test lands a set with a heart beside it and a pass whose
only unplaced heart stays in staging. Ledger only.
