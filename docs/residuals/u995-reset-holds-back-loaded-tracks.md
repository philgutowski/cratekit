---
title: A source change, Look again or a reload drops the phone's loaded tracks, which the Mac then holds back for fourteen days
found: at the review of #1159, U995, 2026-12-01.
issue: no
---

**The mechanism.** `queue.reset` drops up to the deal size plus the tracks
loaded ahead, and a reload loses them too. The Mac recorded each as dealt to
this phone, and `deck.order` holds a dealt track nobody swiped back for
`swipe.unanswered_days`, fourteen by default.

**Measured cost.** Up to about nine tracks per reset are withheld from that
phone for two weeks. Not measured on a real library.

**Closes when:** the phone keeps its loaded deck across a reload, or the
service learns which dealt tracks a phone dropped unseen. Ledger only.
