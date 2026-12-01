---
title: crate status prints a run id that crate run show refuses, since status keeps no run record
found: at review round one of #1265, R-2353, 2026-12-01.
issue: no
---

**The mechanism.** Since R-2353 `crate status` keeps no run record of a call
that answers, but its envelope and its human render still carry a run id
(`cli/render.py`, the `run:` line). `crate run show <that id>` answers
blocked, "no run recorded with the identifier", and points at `run decide`.

**Measured cost.** Driven: on main the same id answers `run.show: ok`. Nothing
false is said and nothing needed is refused; every failed run already has the
same shape.

**Closes when:** the status envelope says its run is not recorded, or `run
show` names a verb that keeps none. Ledger only.
