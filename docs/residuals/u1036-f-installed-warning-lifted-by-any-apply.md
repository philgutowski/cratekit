---
title: Any applied service run lifts the installed Trash warning, a favourites only one included
found: at the review of #1280, U1036, 2026-12-01.
issue: no
---

**The mechanism.** `swipe.status.trash_refusal` reads a Trash refusal as past once any later service run is kept `applied`; a run that only placed favourites never asked the Trash.

**Measured cost.** Driven at the round two review: the row turns to info ("a run has applied since; the next removal asks the Trash again"), which is true, while the service still cannot write the Trash; the fix pointer is gone until the next removal refuses.

**Closes when:** the service keeps whether a run asked the Trash, and only such a run lifts the warning.
