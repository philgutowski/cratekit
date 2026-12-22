---
title: An adopt move job interrupted between its additions and removals cannot be resumed once the write code changes, and fails for good
found: at the review of #1681, U1178, 2026-12-22.
issue: no
---

**The mechanism.** A job `adopt move` queues carries the rule's key, so its
worker refuses `rehearsal-required` when the job's frozen digest has no equal
rehearsal of today's write code. `crate adopt move --rehearse` rehearses
today's plan, whose digest differs from a half finished job's, so nothing
can clear the job, and its retry is spent.

**Measured cost.** Driven with `rb_writer.remove_memberships` failing, then
the fingerprint changed: the job ended failed and not retryable, nothing
written by the refused resume. A new rehearsed run finished the move, which
is what the refusal names. A dead job and a second run, no data lost.
`adopt apply` behaves the same way (U1096).

**Closes when:** `adopt move --rehearse --job JOB` rehearses a job's frozen
plan, or the refusal of a half finished job names the new run plainly.
Ledger only.
