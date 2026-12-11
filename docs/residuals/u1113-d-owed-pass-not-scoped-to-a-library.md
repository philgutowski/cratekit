---
title: sync land --pass-run accepts a quiet pass a land run recorded whatever library it was run on
found: at the review of the U1113 branch, round two, 2026-12-11.
issue: no
---

**The mechanism.** A pass whose `sync all` queued nothing new is known to
`--pass-run` by its land run's record, under `owed_pass_run`
(`sync_land._known_pass`). Run records are not kept per library, so the same
run is accepted on another library, where a pass known by its intake jobs or
its download is checked by library.

**Measured cost.** Driven at review on the predicate alone: True for another
library's quiet pass. Two libraries sharing one state folder were not driven,
and the continued pass then lists that library's own owed tracks under the
other's run name, so the reachability and the cost are unmeasured.

**Closes when:** the land run records the library its quiet pass ran on, and
`_known_pass` compares it. Ledger only.
