---
title: An abort recorded at a set's account gate without continuing leaves its kept mix until the day's bound and another fetch
found: at the build of #1553, U1129, 2026-12-17.
issue: no
---

**The mechanism.** `intake set` over a mix URL whose page names the set
keeps the fetched recording when it stops at `intake.set.account.confirm`
(U1129), for the run that answers the gate. An `abort` answered with
`--continue`, or followed by the verb rerun with `--run`, ends a pass that
removes it. An `abort` recorded by `crate run decide` alone, or by `crate run
retire`, reaches no code of the intake verb, so the folder stays until a later
fetch of any mix finds its download past `fetch.KEPT_HOURS` (24) and sweeps
it, or the same address is fetched again. No verb sweeps it on a schedule.

**Measured cost.** Disk space under the installation state root, a few
hundred megabytes per abandoned set, never library state. Read from the
source, not driven: `run decide` without `--continue` runs no intake code.

**Closes when:** `run decide` and `run retire` tell the owning verb an abort
was recorded (a hook in `cli/verbs/runs.py`, outside U1129's area), or doctor
reports and offers to clear `mix_scratch`. Ledger only: disk space alone
meets none of the board bar's four costs.
