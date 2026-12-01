---
title: A disliked version left on a playlist as a doubt is settled and never asked about again
found: at the build of #1165, U1001, 2026-12-01.
issue: no
---

**The mechanism.** Two listed tracks carrying the version's ISRC, or its
folded artist and full title, are a doubt. The track stays and the plan says
so. Once every synced playlist read whole, the version settles anyway
(`swipe/unlist.py`, `plan`). That was the conservative call, so a doubt is
not repeated on every pass.

**Measured cost.** By design. A doubt is shown once on the gate screen and
in the report, and a person takes the track off by hand.

**Closes when:** Phillip asks for doubts to stay queued, or for a verb that
lists them. Ledger only.
