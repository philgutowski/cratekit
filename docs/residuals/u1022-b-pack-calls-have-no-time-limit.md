---
title: A deal or playlists call that never answers has no time limit, so Fill now stays on Packing and the source sheet shows no loaded line
found: at the review of #1238, U1022, 2026-12-01.
issue: no
---

**The mechanism.** `api.call` in `swipe/web/api.js` sets no timeout, and `showLoaded` in `app.js` runs only after the playlists call settles. A request the network holds open leaves Fill now disabled and the source sheet empty of its loaded line.

**Measured cost.** Driven in Chromium with the fake holding the deal, and then playlists, open: Packing at 1, 10, 30 and 60 seconds; Loading playlists for 30 seconds. What iOS Safari's own timeout does on a captive plane network is unmeasured.

**Closes when:** the phone's JSON calls carry a time limit that ends as no answer (status 0), and the loaded line is drawn before the tree is asked for. Ledger only.
