---
title: crate status fails whole on a run record that loads but whose verb is not a name, at the old gate fold
found: at review round two of #1265, R-2353, 2026-12-01.
issue: no
---

**The mechanism.** `_run_report` in `cli/status.py` calls `gates.old_gate`
outside any handler; a record that loads with `"verb": ["x"]`, an open gate,
and an age past the retire threshold raises `TypeError` there. The glance's
`gate_runs` wraps the same step. The comment at the load failure line, "never a
crash that hides the runs beside it", holds for a load failure only.

**Measured cost.** Driven with a hand written record: exit 1,
`internal-error`, no checks, no glance. The same on main. No producer was
driven; no verb writes a list as a verb, so reachability is unmeasured.

**Closes when:** the fold's step is wrapped as `gate_runs` wraps it. Ledger only.
