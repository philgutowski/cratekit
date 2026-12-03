---
title: Sift's genre sheet marks the track's genre word, not the folder it files into
found: at review round one of #1354, U1065, 2026-12-03.
issue: no
---

**The mechanism.** `loadGenres` in `swipe/web/app.js` marks a folder current
when its word equals the track's genre word, as it did before U1065. A track
whose genre is Indie Rock files into NonElectronic / Rock, yet no folder is
marked. After a folder is chosen the card's label shows the word sent, so
NonElectronic's Pop reads `NonElectronic / Pop` while Rock reads `Rock`.

**Measured cost.** Driven in the browser harness by review round one: the
person cannot see on the sheet which folder a track with an alias genre sits
in, and the label's wording differs between folders. Nothing is written
wrongly; the word sent files the track where the person chose.

**Closes when:** the deal item or the genres reply says which folder a track's
genre files into, and the sheet marks that folder and labels the card with the
folder's name. Ledger only.
