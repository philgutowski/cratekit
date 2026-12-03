---
title: Whether Sift's top controls draw sharp on the iPhone with their glass on a layer behind them is unmeasured, and the edge ring sits outside the blur
found: at the review of #1348, U1060, 2026-12-03.
issue: no
---

**The mechanism.** U1060 moved each glass control's fill and backdrop filter from the element that draws its text and icon onto a `::before` behind it, in `src/cratekit/swipe/web/app.css`, so nothing filtered, masked or translucent holds the content. Linux cannot drive WebKit's compositing, so whether the phone now draws the controls as sharp as the status bar is unread. Two levers remain if it does not: the deck veil, `.topbar::before`, is still a masked backdrop blur beneath the controls (a sibling, not an ancestor), which could be split so no masked layer sits under them; and the brief's fallback, a flat translucent fill with no backdrop filter on the controls. Separately, the layer sits inside each control's 1 px border, so the edge ring shows the backdrop unblurred: round two measured a hairline brighter at the controls' foot while a card is dragged under them in dark mode.

**Measured cost.** Unmeasured on the phone. The edge ring is cosmetic, a hairline while dragging.

**Closes when:** Phillip's next look at the Home Screen app, from a screenshot taken on the phone itself, reads the controls sharp, or the fallback above is built and recorded. Ledger only: it closes at an attended look.
