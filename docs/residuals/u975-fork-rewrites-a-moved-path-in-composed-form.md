---
title: A path the fork moves comes out in composed form whatever form it was stored in
found: at the review of #1105, U975, round two, 2026-11-30.
issue: no
---

**The mechanism.** Round one made `_moved` and `_moved_prose` in
`cli/fork.py` compare a stored path with the source root in composed (NFC)
form, so a decomposed root matches. They also write the moved value back in
composed form, so a decline's `resolved` path stored decomposed and a
calibration note are rewritten composed on the fork.

**Measured cost.** Driven by a one line script in the round two review; no
reader of either value was driven. Every comparison in the product passes
through `locations.norm_for_compare`, which makes the two forms equal.

**Closes when:** the moved value keeps the stored form of its remainder, or a
reader is shown to compare it raw.
