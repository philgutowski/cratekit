---
title: The swipe app's top bar may still read soft if Safari's own top blur reaches past U1020's floor
found: at the review of #1305, U1043, 2026-12-02.
issue: no
---

**The mechanism.** On `main` before U1043 the glow, `#app::before`, was already at `z-index: -1` inside `#app`, which isolates its stacking, so in Chromium the top bar already painted above it. U1043 gives the bar its own layer and removes the glow's `filter: blur(30px)`, the one change that alters rendering, on the reading that WebKit rasterizes a blurred layer at low resolution and composites the bar through it. Neither cause can be driven on Linux. If the bar still reads soft on Phillip's iPhone, a cause U1043 does not touch fits his report as well: Safari's own soft blur under its status area reaching further down than U1020's 62px floor, which would also explain sharp status icons over soft controls.

**Measured cost.** None measured here; Chromium renders the bar sharp on `main` and on the branch.

**Closes when:** Phillip reads the bar sharp in a Safari tab and the Home Screen app, or, if it is still soft, the next card measures how far Safari's top blur reaches and moves the floor. Ledger only.
