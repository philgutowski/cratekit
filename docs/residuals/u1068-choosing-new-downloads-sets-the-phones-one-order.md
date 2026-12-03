---
title: Choosing New downloads sets the phone's one order to Newest added, so Whole library keeps it after
found: at the review of #1362, U1068, 2026-12-03.
issue: no
---

**The mechanism.** The phone keeps one order for every source (`swipe.order`, U1046). The brief asks New downloads to be newest first by default while the phone's order still applies if changed, so choosing it writes Newest added to that one setting (`app.js`, `#new-choice`). Choosing Whole library or a playlist after keeps Newest added, and choosing New downloads again resets an order chosen since.

**Measured cost.** Driven on a copy of the browser harness at review: Shuffle, then New downloads, then Whole library deals with `order=newest` and the Order row shows Newest pressed. Nothing is lost and the row shows the order in force; the person changes it back with one tap.

**Closes when:** the phone keeps an order per source, or Phillip says the shared order is what he wants. The conservative reading of the brief was taken; ledger only.
