---
title: A lapsed backup acknowledgment or an open rekordbox closes an approved adoption when its job is run late
found: at the round one review of #1972, U1213, 2026-12-27.
issue: no
---

**The mechanism.** `adopt move` checks the acknowledgment before it touches its job, so a late run refuses and the job stays queued. `adopt apply --job` leaves it to the worker, whose refusal fails the item, and the job closes. An approval found days later through the owed list is likely to meet exactly that, and must be planned and approved again. This was so before U1213, and changing it is an end the card does not name.

**Measured cost.** One more plan, rehearsal and approval. Nothing is written, and the refusal says why.

**Closes when:** `adopt apply --job` checks what a person can put right before it claims its item, as `adopt move` does. Ledger only.
