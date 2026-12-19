---
title: The menu bar app lists the intake unland gate with Apply enabled, and an Apply from it always refuses
found: at the review of #1613, U1156, 2026-12-19.
issue: no
---

**The mechanism.** The menu bar app lists every waiting gate. `intake.unland.confirm` is shown as "False match removal" with Apply enabled, but the verb refuses any answer recorded as `app` or as a phone, `refused-by-policy`, since only `crate swipe apply` writes the live database with no person at its gate. The Swift side (`GateScreen`) was not changed by this card, whose container has no Swift toolchain.

**Measured cost.** Driven on the Python side: the app's answer refuses with nothing written, and a person's answer on the same run then applies. The tap that always fails was not driven in the app.

**Closes when:** `GateScreen` marks `intake.unland.confirm` unavailable to the app, in a Swift card. Ledger only: nothing is written and the refusal says why.
