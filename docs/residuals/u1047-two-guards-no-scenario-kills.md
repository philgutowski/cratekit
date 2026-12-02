---
title: The measured track size in the margin and the v3 upgrade's key repair kill no scenario
found: at the review of #1313, U1047, 2026-12-02.
issue: no
---

**The mechanism.** `fits()` divides the room by the average size of the tracks held, falling back to 450 KB; the margin scenarios use 450 KB clips, so the constant and the measure read alike. The version 3 upgrade writes each row's `answer` as a string and `seq` as a number so the order index holds it; every writer of versions 1 and 2 already did, and the review checked both producers and found no row the repair changes.

**Measured cost.** Maintainer facing: two guards the author could not kill. Nothing a person pays.

**Closes when:** a scenario with clips of another size, or a row with no key, is added. Ledger only.
