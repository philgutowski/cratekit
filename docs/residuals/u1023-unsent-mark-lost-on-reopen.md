---
title: An unsent vocals or energy mark disappears from the card when the app is reopened
found: at the review of #1242, U1023, 2026-12-01.
issue: no
---

**The mechanism.** The card's mark for an answer not yet sent lives on the track object in memory (`handLocal`, `energyLocal`). Reopened offline, the same track comes back from the pack without it, while the outbox still holds the answer and sends it later. Vocals behaved so before U1023; energy mirrors it.

**Measured cost.** Driven by the review: tap High offline, reload, the card shows nothing chosen; the answer is still sent and recorded. The person may tap again, which replaces the unsent answer with the same value.

**Closes when:** `renderJudge` reads an unsent answer for the row from the outbox. Ledger only.
