---
title: The key contrast floor and the block length are pinned from one side or not at all
found: at the review of #341, U160, 2026-11-03.
issue: no
---

A review drove the floor at 0.3 and at 1.0 and all 33 key tests passed, before the fixture added at that review; a block of 86 frames passes too, and the three bin spread inside `key_contrast` is unpinned. A real track under the floor would go `skipped-no-key` and lose its head, tempo and energy with its key, since `light.analyse` maps None to that terminal. None of the 531 measured tracks falls under 0.31, so no producer is known. The fixture added at the review pins the floor below a chord buried in noise, measured 0.28; the block length and the spread's definition remain unpinned. Measured by round two: the floor may move within 0.1 to 0.278 with a green suite.
