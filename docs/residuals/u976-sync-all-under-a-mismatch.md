---
title: crate sync all under another account logs in twice and still raises its favourites gate
found: at the review of #1106, U976, 2026-11-30.
issue: no
---

**The mechanism.** `sync all` reads the account twice in its plan, and a
refused open holds nothing, so each read logs in again. The plan honestly
carries `provider-account-mismatch` for both reads and still offers
`would_queue: favorites` at `sync.all.favorites.confirm`.

**Measured cost.** Driven at the review: exit 10 at the gate, 2 logins and 4
account calls. Nothing false is said; a person is asked a question over a sweep
that cannot run.

**Closes when:** a mismatch in the plan's reads ends the plan before the gate.
Ledger only.
