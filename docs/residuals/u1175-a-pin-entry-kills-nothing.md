---
title: The day pin's entry for the mirror's edits kills no test
found: at the review of #1690, U1175, 2026-12-22.
issue: no
---

**The mechanism.** `tests/_today.py` pins the day in `cratekit.swipe.energies`, `cratekit.tagging.peak` and `cratekit.organize.mirror_edits`. Dropping `mirror_edits` from `DAY_READERS` leaves the energy, peak and tag peak files green, since the writes they drive take the day from the other two. The entry is defensive and nothing proves it is needed.

**Measured cost.** None: a test only seam. A write that read the day through `mirror_edits` alone would be pinned, but no test reaches it.

**Closes when:** a test drives a write whose day only `mirror_edits` reads, or the entry is removed. Ledger only.
