---
title: A quick Undo tapped while the next card is held mid drag answers the restored track
found: at the review of #1236, U1021, 2026-12-01.
issue: no
---

**The mechanism.** The quick Undo's click is ignored while a card is `busy` or `leaving`, not while it is held by a drag. Delete track 1, hold track 2 past the Keep threshold, tap Undo with another finger, let go: track 1 is back on top and takes the Keep, and track 2 is never answered. Also, on phones 667 points tall and shorter, the bar covers part of the next card's Keep and Delete stamps for its five seconds.

**Measured cost.** Driven with a mouse held and a programmatic click; two touch sequences through Chromium's touch pipeline did not deliver the click, and iOS Safari was not measured. The stamps were measured by screenshot at 375x667 and 320x568.

**Closes when:** `gesture.js` exposes a drag in progress and the click guard reads it, and the bar sits clear of the stamps on short phones. Ledger only.
