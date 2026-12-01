---
title: Sift's Home Screen frame fix rests on a reading of one screenshot, never on an iPhone
found: at the review of #1274, U1032, 2026-12-01.
issue: no
---

**The mechanism.** `app.js` gives the frame the screen's height when an iPhone's Home Screen app reports a viewport shorter than its screen by its own top inset. The cause was read off Phillip's screenshot: about 94pt below the four buttons, against the 42pt a healthy frame leaves (34 of bottom inset and 8 of padding), which is within a few points of the 101 that a frame short by the 59pt top inset leaves. No iPhone was driven, so whether `innerHeight` reads short there, at launch and after a turn, is unmeasured. If the phone is healthy the gate never fires and the spacing alone applies; if it is short by something other than its inset, the band stays.

**Measured cost.** Not driven on iOS. Emulated in Chromium by `frame_standalone`.

**Closes when:** the Home Screen app on Phillip's iPhone shows the four buttons just above the home indicator. Ledger only.
