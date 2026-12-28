---
title: The placeholder track skill gives back the app access a sync may still hold for its visit
found: review of #1974, U1215, 2026-12-27.
issue: no
---

**The mechanism.** The `placeholder-track` skill ends by releasing full screen
control and the app. A sync now holds the app access from its first minutes
until its visit, so a placeholder track asked for between the two could give
it back.

**Measured cost.** Not driven: whether the release drops the grant is not
known. At worst Phillip is asked for the app access once more at the visit.

**Closes when:** the skill keeps the app access while a sync of the same
sitting still owes its visit, or a sitting shows the grant outlives the
release. Ledger only: one more dialog, nothing lost.
