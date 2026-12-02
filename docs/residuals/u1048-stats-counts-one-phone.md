---
title: Sift's Stats count only what this phone gave since its storage was last cleared
found: at the build of #1315, U1048, 2026-12-02.
issue: no
---

**The mechanism.** The swipes, days and answers on the Stats sheet are a tally in the phone's local storage (`swipe.tally`, `src/cratekit/swipe/web/stats.js`), written as answers are given and taken back. Answers given on another phone, before this card landed, or before the browser cleared the app's storage are not in it; the sheet says since when it counts. A count from the Mac's own record (`crate swipe verdicts`) would need a new route.

**Measured cost.** None false: the sheet names its start date. A DJ with two phones sees each phone's own share.

**Closes when:** a route gives the Mac's counts by day and kind and Stats shows them beside the phone's, or Phillip says the phone's own counts are enough. Ledger only.
