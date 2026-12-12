---
title: A mark or twin answered abort is asked again on the next pass
found: at the review of #1514, R-2667, 2026-12-12.
issue: no
---

**The mechanism.** An owned whole playlist is named, and with `--pairs` planned at its gates, until it is both marked and twinned (U1116, R-2667). An `abort` answer records nothing about the playlist, so the next pass plans a fresh run and asks again.

**Measured cost.** Driven in the review: the mark answered `abort` as `app` with `--expect-digest` and `--continue`, and the next `sync land --pairs` planned a fresh mark run waiting again. A person who says no is asked every night; there is no way to decline a playlist for good. Whether there should be is Phillip's call.

**Closes when:** a decline per playlist is recorded and honoured, or Phillip decides asking each pass is right.
