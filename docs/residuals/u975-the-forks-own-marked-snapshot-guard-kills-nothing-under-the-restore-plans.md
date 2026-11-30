---
title: The fork's own refusal of an unmarked snapshot kills no test, since the restore plan refuses one again under it
found: at the mutation table of #1105, U975, row F7, 2026-11-30.
issue: no
---

**The mechanism.** `snapshot_for_fork` in `cli/fork.py` resolves the snapshot
with `accept_unrecorded=False`, and `fork_library` plans the database half
through `backup.plan_restore` with `accept_unrecorded=False` again. Reverting
the first alone (row F7 of `docs/mutation/u975.md`) kills 0 of 23,654, since
the second refuses the same unmarked snapshot before the first write.

**Measured cost.** None while both layers stand. The composite, both reverted
together, was not measured: the driver's rows each edit one place and the
table is at its cap of 25.

**Closes when:** the composite row is measured, or one of the two layers is
removed and the other is the named guard.
