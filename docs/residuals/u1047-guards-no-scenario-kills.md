---
title: Four U1047 guards kill no scenario, among them the margin's measured track size and its stop when nothing fits
found: at the review of #1313, U1047, 2026-12-02.
issue: no
---

**The mechanism.** `fits()` divides the room by the average size of the tracks held, falling back to 450 KB; the margin scenarios use 450 KB clips, so the constant and the measure read alike. The version 3 upgrade writes each row's `answer` as a string and `seq` as a number so the order index holds it; every writer of versions 1 and 2 already did, and the review checked both producers and found no row the repair changes.

A deal bound by the room asks for no more than fits (`roomBound`); since the round one fix stores no more than fits beside what was let go, asking for six only fetches clips it then lets go, so no scenario tells the two apart.

A deal at the margin that loaded tracks, stored none and made no room ends its run (`!fitting && loaded.length`); with it removed the review drove 65 deals in about 3 seconds against clips that fail, but no scenario in the suite reaches it.

**Measured cost.** Maintainer facing: four guards the author could not kill. Nothing a person pays.

**Closes when:** a scenario with clips of another size, or a row with no key, is added. Ledger only.
