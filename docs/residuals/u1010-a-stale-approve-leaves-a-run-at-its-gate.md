---
title: A phone's Approve refused as changed inside its run leaves that run open at the swipe apply gate
found: at the review of #1205, U1010, 2026-12-01.
issue: no
---

**The mechanism.** `swipe/approve.py` plans and compares the phone's digest before it drives `crate swipe apply`, so an ordinary stale Approve mints and runs nothing. If a batch lands in the window between that check and the run, the run offers another digest, `run decide --expect-digest` refuses with `decision-digest-mismatch`, and the Approve answers 409 `approval-stale` with nothing written. The dispatched run is left waiting at `swipe.apply.confirm` with no decision, so `crate status` reads attention `gate` naming it until a person answers or retires it. U994's unattended run leaves a run the same way on any refusal at its decide.

**Measured cost.** Driven by the review with a planted wrapper on the window: nothing is written, and the glance says `gate` over a run nobody will continue. Maintainer clutter; a later answer is still gated as normal.

**Closes when:** an Approve or an unattended run refused at its decide retires its own run (`run retire`), with a test that the glance reads `ok` after. Ledger only.
