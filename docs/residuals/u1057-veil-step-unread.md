---
title: No test reads the top veil's pixels, so a weaker band across the controls or an unmasked sheet veil would pass
found: at the review of #1340, U1057, 2026-12-02.
issue: no
---

**The mechanism.** `floating_glass` in `tests/browser/swipe_app.cjs` reads the veil's geometry and its mask's first stop, not what it draws. The round one reviewer reverted the sheets' veil height to U1044's, removed the sheets' mask, and put a half alpha band across the controls ahead of the solid stop (the look Phillip reported after U1044); each passed every scenario.

**Measured cost.** None on the branch, whose mask is solid to the controls' foot. A later change bringing back Phillip's band would pass the suite.

**Closes when:** the scenario samples the screenshot at a fixed column from the top edge to the controls' foot and finds no step, and reads where each sheet's veil ends. Ledger only.
