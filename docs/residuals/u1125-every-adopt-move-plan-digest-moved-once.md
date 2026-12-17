---
title: Every adopt move plan's digest changed once with U1125, an unmarked library's too, by the zero count for the new left reason
found: at the review of #1542, U1125, round one, 2026-12-17.
issue: no
---

**The mechanism.** `adopt.move.LEFT_REASONS` gained `in-peak-without-the-mark`, and a move plan counts every reason, zeroes included, inside what it digests. So a plan built on this build differs from the same plan on the build before, whether or not any track is marked.

**Measured cost.** Measured by the reviewer, `origin/main` against the branch over seven unmarked cases: adoption plan digests equal 7 of 7, move plan digests different 7 of 7, empty plans included. A move plan approved or rehearsed on the old build reads stale once on the new one and is planned again; nothing is written wrongly.

**Closes when:** it has happened once on the live library, at the first `adopt move` after this lands. Ledger only.
