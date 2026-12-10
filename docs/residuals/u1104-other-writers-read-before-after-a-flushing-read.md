---
title: Five other writers take their reading before after reads that flush on SQLAlchemy 2.1, so their own SQL check misses work already pending on the handle
found: at the build of #1465, U1104, 2026-12-10.
issue: no
---

**The mechanism.** U1104 moved the `sync twins` write's reading before to the
start of the write, with the automatic flush suspended. The same shape stands
in `sync/pair_reverse.py`, `favorites/split.py`, `favorites/order.py`,
`intake/redate.py` and `intake/rotate.py`: each reads `node_tables` after a
recheck, the gates and the capture, whose textual reads flush the session on
SQLAlchemy 2.1, so a change pending on the handle before the write would sit
in both readings and the writer's own comparison would not see it. The
guarded commit's whitelist and, where the handle is marked, the adds only
check still refuse it.

**Measured cost.** Not driven, so the reachability is unmeasured: no producer
of work pending on the handle before one of these writes was driven, and
their callers were not read for one. A defence in depth gap, and the Mac's
full battery read the five writers' suites green on 2.0.

**Closes when:** each takes its reading before first under `no_autoflush`,
with a test forcing a flush in its recheck. Ledger only.
