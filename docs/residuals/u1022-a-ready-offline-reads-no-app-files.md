---
title: Ready offline counts the pack but never reads whether the app's own files are kept, so it can say ready where the app cannot open
found: at the review of #1238, U1022, 2026-12-01.
issue: no
---

**The mechanism.** `readyLine` in `swipe/web/app.js` reads the pack and the browser's persistence, never whether the service worker installed and holds the shell. On a plain `http` origin, where no worker registers, a fill ends `Ready offline: 12 tracks` and the offline reload fails.

**Measured cost.** Driven on `http://sift.test` in Chromium. The one producer checked, the service, binds loopback only, so a phone arrives by Tailscale's HTTPS front and the worker registers; a worker that failed to install on https was not driven.

**Closes when:** the line also reads `navigator.serviceWorker.controller` and the shell cache, and says when the app itself would not open offline. Ledger only.
