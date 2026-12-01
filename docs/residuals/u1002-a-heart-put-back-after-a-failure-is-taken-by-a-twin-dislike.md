---
title: A heart put back between a failed unheart and its rerun is taken by a second dislike of the same track
found: at round two of the review of #1166, U1002, 2026-12-01.
issue: no
---

**The mechanism.** Two disliked favourites that match one heart take it off
once in a pass. If that pass fails after the first took it and before it
settled, and a person hearts the track again before the rerun, the first
version is left (a heart was taken for it) but the second matches the heart
and takes it (`swipe/unheart.py`, `plan`).

**Measured cost.** Driven on the engine with hand built versions: the plan
was the first left, the second take off. The producer, a person hearting the
track in that window, was not driven, and two dislikes of one track on two
rows is itself rare.

**Closes when:** a heart the ledger records as taken for any version is
never taken again by another. Ledger only.
