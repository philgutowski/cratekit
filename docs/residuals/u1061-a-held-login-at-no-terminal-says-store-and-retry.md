---
title: A crate login held with nobody at a terminal says store the credential and retry, which is held again
found: at the review of #1349, U1061, 2026-12-03.
issue: no
---

**The mechanism.** `crate login` run with no controlling terminal over an item another recorded interpreter reads is held (`KeychainSaveHeld`, remedy `set-credential`), and the login verb renders "store the credential named below, then retry". A retry with nobody at a terminal is held again; what works is running it at a terminal.

**Measured cost.** Driven at review round two through the login verb. No flow seen runs login without a terminal.

**Closes when:** the held save carries a remedy that says to run it at a terminal. Ledger only.
