---
title: On an xml bridge intake tree, a job with no recorded name is asked for before the landing says --jobs needs a native tree
found: at round one of the review of #1751, U1205, 2026-12-23.
issue: no
---

**The mechanism.** `intake land --jobs` judges its jobs, and so reads a missing name from the account, before it reads the intake tree's medium.

**Measured cost.** Driven at the review on a bridge fixture with the playlist gone: the refusal names the missing playlist and not the bridge, after one listing of the account. Nothing moves either way.

**Closes when:** the medium is judged before the jobs. Ledger only, since `--jobs` never lands on the bridge.
