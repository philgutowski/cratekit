---
title: Whether WebKit masks the top veil's backdrop blur, and whether Safari tints its bar from it, is unmeasured
found: at the review of #1310, U1044, 2026-12-02.
issue: no
---

**The mechanism.** U1044's veil, `.topbar::before` and `.sheet::before` in `src/cratekit/swipe/web/app.css`, is an absolute element reaching the screen's top edge with a backdrop blur faded by `mask-image`. Chromium draws it as meant. Two WebKit behaviours cannot be driven on Linux: whether iPhone Safari applies the mask to the backdrop blur (if not, the blur ends in a hard edge at the controls' foot), and whether a Safari tab tints its own top bar from an absolute element at the top edge, which U1020 saw only for a fixed one. The same class as R-2452.

**Measured cost.** Not driven; only Phillip's iPhone shows it.

**Closes when:** Phillip reads the top of Sift in a Safari tab and the Home Screen app and the blur fades softly with no tinted band. Ledger only.
