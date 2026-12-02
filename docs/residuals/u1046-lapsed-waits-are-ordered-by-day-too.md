---
title: A deal by date added orders the lapsed waits by day too, a call the card left open
found: at the build of #1312, U1046, 2026-12-02.
issue: no
---

**The mechanism.** The card keeps never judged rows first and lapsed waits after. It does not say how the lapsed group is ordered under Newest or Oldest. `deck.order` sorts both groups by the day added, so under a date order a lapsed row no longer comes in the order its wait lapsed. The shuffle keeps the longest lapsed first, unchanged.

**Measured cost.** None driven. It is the conservative reading of "sort by date added", and the phone sorts what it holds by day anyway, so the two halves agree.

**Closes when:** Phillip confirms it, or asks for the lapsed group to keep its lapse order. Ledger only.
