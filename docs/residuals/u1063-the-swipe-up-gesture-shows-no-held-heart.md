---
title: A favourite given by Sift's swipe up gesture never shows the held heart, only a press of the button does
found: at the review of #1351, U1063, 2026-12-03.
issue: no
---

**The mechanism.** `app.js` holds the heart at once only in the button's
click handler, where the card flies off after; a swipe up answers as the card
leaves and the next track is drawn, so the held state is never shown for it.
The brief left the stamp and the gesture unchanged.

**Measured cost.** Driven by the review with an observer on the button: a
swipe up leaves it plain while the favourite reaches the outbox. Nothing is
lost; the card's own stamp names the answer before it is let go.

**Closes when:** a later Sift card wants the heart to flash on the gesture
too. Ledger only.
