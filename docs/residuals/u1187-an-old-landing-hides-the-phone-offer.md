---
title: A landing left at its gate turns off the phone's offer of any other landing until it is retired at the Mac
found: at the review of #1676, U1187, 2026-12-22.
issue: no
---

**The mechanism.** `swipe.landing.offered` shows a phone a landing only when exactly one run waits at `intake.land.native` and every run record reads. A landing planned twice, or an old one left at its gate, makes two, and the phone is shown neither, its card saying more than one landing waits; an unreadable run record does the same.

**Measured cost.** Driven at the review: two plans of one folder left both runs waiting and the phone read `waiting: false` with that note. The feature is unavailable until the older run is retired with `crate run retire`, which the GUIDE names. Conservative, and said; nothing is written.

**Closes when:** the phone is shown the newest landing of a folder when the older is the same folder's superseded plan, or the menu bar app offers to retire the older. Ledger only.
