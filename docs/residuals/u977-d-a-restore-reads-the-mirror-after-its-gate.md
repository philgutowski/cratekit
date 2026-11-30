---
title: A restore of the mirror reads whose the mirror is only after its gate is answered, so a person approves a plan the run then refuses
found: at the review of #1107, U977, round one, 2026-11-30.
issue: no
---

**The mechanism.** `crate restore run --from-backup --include-mirror` offers
its gate with the mirror in the plan before `plan_restore` lists the mirror;
the listing runs in the second act, under the gate, through
`backup_owner.assert_mirror_restorable`, and refuses there
(`backup-destination-foreign`, or `backup-destination-unreadable`). A snapshot
mismatch, read by `resolve_snapshot` before the gate, refuses earlier.

**Measured cost.** Driven at round one: the first act exits 10 offering the
mirror, the second exits 30 (41 when unlistable). Nothing is pulled or
cleared, so the cost is one approval given over a plan that cannot run.

**Closes when:** the offer reads the mirror's marker before the gate, as it
reads the snapshot's. Ledger only.
