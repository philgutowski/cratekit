---
title: A synced playlist the account no longer lists keeps every disliked version from settling
found: at the review of #1165, U1001, 2026-12-01.
issue: no
---

**The mechanism.** `swipe unlist` leaves a synced playlist the account no
longer lists, as `unlisted`. While any synced playlist is left, no version
settles (`swipe/unlist.py`, `read` and `plan`). So a playlist deleted on the
account, still named by the sweep cursor or the taken record, keeps every
recorded dislike queued, and every pass reads every synced playlist again.

**Measured cost.** Driven by the reviewer: the queue never drains. Nothing
is lost and the report names the playlist each time, so the cost is reads
and a repeated line.

**Closes when:** the read reuses `sync removed`'s not found sighting and
retirement (U320), so a retired playlist no longer stops a settlement.
Ledger only.
