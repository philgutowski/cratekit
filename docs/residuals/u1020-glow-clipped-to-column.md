---
title: The swipe app's glow is clipped to its 520px column on a wide screen
found: at the review of #1235, U1020, 2026-12-01.
issue: no
---

**The mechanism.** U1020 made `#app::before` absolute rather than fixed, so Safari no longer tints its top bar from it. `#app` has `overflow: hidden` and a 520px maximum width, so on a screen wider than that the glow is sized to and clipped by the column.

**Measured cost.** Driven by the review with screenshots: at 390 wide the two differ by at most 3 per channel; at 1024 wide the glow is a tinted column with hard vertical edges. An iPad or desktop only, cosmetic.

**Closes when:** the glow is drawn by an element that spans the viewport without being fixed, or the column look is accepted. Ledger only.
