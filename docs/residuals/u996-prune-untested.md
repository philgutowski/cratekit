---
title: The phone's startup prune of answered rows its outbox no longer holds is held by no test
found: at the review of #1160, U996, 2026-12-01.
issue: no
---

**The mechanism.** At startup `app.js` calls `pack.prune` with the outbox's
answer ids, deleting a pack row marked with an answer the outbox lost (its
`localStorage` cleared while IndexedDB was kept). Replacing the call with a
resolved promise passes every browser scenario.

**Measured cost.** None driven. Without it such a row stays on the phone and
counts against a refused space cap.

**Closes when:** a browser scenario clears the outbox alone and reads the pack.
Ledger only.
