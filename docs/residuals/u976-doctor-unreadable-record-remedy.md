---
title: Doctor answers an unreadable account record with the remedy report-defect
found: at the review of #1106, U976, 2026-11-30.
issue: no
---

**The mechanism.** `provider-account-record-unreadable` carries a step,
"repair or restore provider_account.json", and no remedy token. Doctor's
`account.binding` row falls back to `report-defect` and does not show the step.
No token fits: a snapshot restore leaves a record that survives rollback.

**Measured cost.** Not produced by the tool, whose writes are atomic; driven at
the review with a corrupt file written by hand. Doctor said "this is a defect;
report it".

**Closes when:** the row carries the refusal's step, or a remedy token for a
state file to repair. Ledger only.
