---
title: Where Sift's frame takes the screen's height in a viewport truly that short, the page scrolls
found: at the review of #1274, U1032, 2026-12-01.
issue: no
---

**The mechanism.** `html` and `body` are 100 percent tall with no overflow rule, so a frame of the screen's height inside a viewport that really is shorter makes the document scrollable; the review panned it 59px with one wheel event in Chromium, the top bar leaving the screen. The gate fires only on an iPhone's Home Screen app short by its own top inset, where the reading is that the viewport is not truly short.

**Measured cost.** Emulated only; whether iOS pans there is unmeasured.

**Closes when:** the frame's case is read on an iPhone, and the page holds its scroll if it is ever truly short. Ledger only.
