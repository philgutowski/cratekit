---
title: crate sync mark --job planned again under a waiting run and refused leaves the run's earlier offer waiting
found: hunting the class of a finding at the review of #1752, U1206, 2026-12-23.
issue: no
---

**The mechanism.** `mark_cli.sync_mark` withdraws its offer when it plans nothing, but a refusal of the job it names is raised first, so a run that waited at `sync.mark.confirm` keeps the offer its earlier reading made. U1206 closed the same shape in `sync twins --job`, whose dispatcher now saves an offer withdrawn before a refusal.

**Measured cost.** Read from the source, not driven. An Approve of such a run would be refused again and mark nothing, so what a person pays is an offer that cannot be taken.

**Closes when:** the refusal of a named job withdraws the mark's offer as the twin's does. Ledger only.
