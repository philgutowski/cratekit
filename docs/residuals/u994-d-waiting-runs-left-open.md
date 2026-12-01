---
title: An unattended run that waits at its gate leaves its run record open
found: building #1158, U994, 2026-12-01.
issue: no
---

**The mechanism.** Every unattended run asks `swipe apply --unattended`,
which records a run at its gate; when the answer as `app` is then refused (the
plan moved, rekordbox opened), the run keeps its recorded answer and is never
continued. The next batch starts a new run, so these accumulate under the
runs directory.

**Measured cost.** Not driven over time. Each is a small file; an answer bound
to its digest cannot apply a moved plan, and `crate run retire` takes old
gates away.

**Closes when:** the service retires the runs it leaves, or a sitting's
`crate run retire` is shown to take them. Ledger only.
