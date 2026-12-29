---
title: Back online with a sheet open, Sift's deck waits for its own retry, up to about half a minute
found: at the review of #2010, U1228, 2026-12-29.
issue: no
---

**The mechanism.** The `online` listener at the end of `src/cratekit/swipe/web/app.js` asks the deck to look again only where the screen is `deck`, so a connection that returns while any sheet covers the deck asks for nothing. The deck then waits for the queue's own retry, which backs off to 30 seconds. U1228 left it, since its card changes the page for Stats alone and this is the same under all four sheets.

**Measured cost.** Driven in Chromium against the fake, with an empty pack and the retries backed off: with no sheet open the card shows at once; with the source sheet or Stats open, and closed 0.7 seconds after the connection came back, the deck went on loading for about 31 seconds more. Nothing is lost and the deck recovers alone. The same on `main` before U1228.

**Closes when:** the listener reads `deckShown()`, which the reviewer drove in a copy and which showed the card at once under both sheets, with a scenario over every sheet. Ledger only.
