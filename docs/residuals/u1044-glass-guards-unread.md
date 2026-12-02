---
title: The floating glass scenario reads neither the short phone's control size nor the dark glass edge
found: at the review of #1310, U1044, 2026-12-02.
issue: no
---

**The mechanism.** `floating_glass` in `tests/browser/swipe_app.cjs` runs at 390 by 844 only, so the `max-height: 640px` rule that keeps the mark, pause and history at 40 px is never read; cutting them to 36 px survives. It reads the glass edge's style, never its colour, so dropping the dark `--glass-edge` (dark mode then takes the light, white at 0.7) survives too.

**Measured cost.** None on the branch: the reviewer measured 40 by 40 at 375 by 553, and the dark edge is declared. Two guards that kill nothing.

**Closes when:** the scenario adds a short phone case reading the controls' size and reads the edge colour in dark. Ledger only.
