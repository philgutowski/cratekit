---
title: The human gate screen prints a rehearsal's differing lines twice, once as a list
found: at the review of #1083, U964, 2026-12-01.
issue: no
---

**The mechanism.** A native landing's screen carries the lines both in `rehearsal_verdict.lines`, which human output renders as a Python list, and under `differs from the rehearsal`.

**Measured cost.** Cosmetic, driven at review: the human screen is longer, the JSON is as specified.

**Closes when:** the human renderer shows the verdict's word and fields and leaves the lines to the prose key.
