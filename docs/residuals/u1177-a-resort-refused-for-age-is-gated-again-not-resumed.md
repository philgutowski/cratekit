---
title: A queued resort refused for its backups' age is gated again, not resumed
found: at the review of #1692, U1177, 2026-12-22, round two.
issue: no
---

**The mechanism.** A queued `route resort` job whose backups turned five days
old after its gate fails its item with `backup-acknowledgment-backup-too-old`.
The item is FAILED for good: `--job` after a fresh backup and a new mint says
the failed items cannot succeed on resume. Every queued job that meets an ages
refusal at its gates behaves the same way.

**Measured cost.** Driven at review: running `crate route resort` again reuses
the kept rehearsal, its verdict `equal`, and after one more gate answer the new
job writes the tree. One extra gate answer, nothing written by the refused job.

**Closes when:** a job item refused for a remedy the person can act on (run a
backup) is resumable after the remedy, or the refusal says to run the verb
again. Ledger only.
