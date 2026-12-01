---
title: The swipe app's Safari tab floor also applies where nothing is drawn under the status area
found: at the build and review of #1235, U1020, 2026-12-01.
issue: no
---

**The mechanism.** The 62px top floor is gated on WebKit and `display-mode: browser`, which CSS cannot narrow further. So it also applies to Chrome and Firefox on iOS (WebKit, their toolbar above the page), Safari with its address bar at the top, Safari in landscape, and an iPhone with no Dynamic Island (the SE's status bar is 20px).

**Measured cost.** Not driven, since no WebKit runs in the container: at most a 62px gap above the top bar in those layouts, the card keeping the rest of the height. Nothing is hidden or untappable.

**Closes when:** Phillip's iPhone shows how much the gap costs in those layouts, and a narrower gate (a script reading the visual viewport, say) is chosen if it matters. Ledger only.
