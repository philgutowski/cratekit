---
title: A phone that loads one shell file old and the other new can show energy buttons that record nothing
found: at the review of #1242, U1023, 2026-12-01.
issue: no
---

**The mechanism.** The service worker races each shell file against the Mac for three seconds and falls back to its cache per file, so the first load after an update can pair an old file with a new one. `app.js` null checks the energy buttons, so an old `index.html` with the new `app.js` runs without them. The reverse, the new `index.html` with the old `app.js`, shows three live energy buttons with no handler: a tap records nothing.

**Measured cost.** Driven by the review with a harness serving the mix; the race that produces it in the field was reasoned from `sw.js` and not driven. The next load, with both files fresh, cures it. The three null checks kill no browser scenario, since none serves an old shell.

**Closes when:** the worker fetches the shell as one versioned set, or a scenario serves each mix. Ledger only.
