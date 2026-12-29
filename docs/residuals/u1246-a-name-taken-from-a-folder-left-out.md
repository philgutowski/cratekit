---
title: A named folder that took the old name of one left out has its first answer refused as stale.
found: at the review of #2031, U1246, 2026-12-29.
issue: no
---

**The mechanism.** The gate records the named folder's rename, `account_mirror._read`, before it asks. When a folder left out was renamed too, onto the name the first one had, its tie reads differently once that is recorded, and the plan the answer rebuilds has another digest.

**Measured cost.** Driven at the review: the answer is refused `decision-stale` though nothing moved, and nothing is written. The next plan and its answer go through.

**Closes when:** the answer's tie is read from the plan's own frozen one, or the rename is recorded by the apply. Ledger only: one refused answer, on two renames at once.
