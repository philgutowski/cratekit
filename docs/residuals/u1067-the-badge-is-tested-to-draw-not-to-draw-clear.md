---
title: The menu bar mark's badge is tested to draw, not to draw clear of the disc
found: at the review of #1360, U1067, 2026-12-03.
issue: no
---

**The mechanism.** `MenuBarMark.image(badge:in:)` cuts a clear ring with `destinationOut` and draws the tone's symbol over the disc's bottom right corner. `MenuBarMarkTests` asserts each tone gives a template image of the right size that draws, but reads none of its pixels, so a composition that drew the badge in the wrong corner, or left the ring uncut, would pass. The container has no Swift toolchain to read the drawn image.

**Measured cost.** Not driven. The reviewer read the drawing handler as correct; the card's attended check on the Mac reads the icon in both appearances, which would show a wrong badge at once.

**Closes when:** a Swift test reads the composed image's bitmap and finds the ring clear and the badge's pixels in the corner, or the attended check reads it right. Ledger only.
