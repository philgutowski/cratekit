---
title: A source switch's release lives only in the page's memory, so a reload before the next deal loses it
found: at the build of #1247, U1027, 2026-12-01.
issue: no
---

**The mechanism.** `Pack.switchTo` (`src/cratekit/swipe/web/pack.js`) keeps the
rows it let go in `this.released`, a set in memory, and the next deal names
them. `pack.js` keeps nothing in localStorage by `tests/test_swipe_web.py`'s
separate stores test, and a new IndexedDB store would be a schema change for
one list. A page reloaded, or a browser that dropped the tab, between the
switch and the next deal forgets the list, and those rows stay held on the Mac
for `swipe.unanswered_days`, as before U1027.

**Measured cost.** Not driven. In the app the next deal follows the switch at
once, so the window is the time one deal takes, or longer while offline.

**Closes when:** the release is kept where a reload reads it back, or the Mac
learns what the phone holds by another seam. Ledger only.
