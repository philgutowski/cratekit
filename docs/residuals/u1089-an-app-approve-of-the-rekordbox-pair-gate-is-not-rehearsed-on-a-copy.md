---
title: An Approve of the rekordbox pair gate in the menu bar app writes the twin playlists with no rehearsal on a copy, which a landing approved there needs
found: at the build of U1089, #1427, 2026-12-09.
issue: no
---

**The mechanism.** The app records Phillip's Approve on `sync.pair.rekordbox`
as `app`, bound to the digest it showed, under that gate's own rules: the
backup acknowledgment under five days, rekordbox closed, and the plan's lists
read again before anything is written (`pair_check.check`). A landing
approved in the app is also refused unless a rehearsal on a disposable copy
matched (U964); `sync pair` has no rehearsal mode, and the attended
crate-sync step rehearses it by hand on a copy. The write adds and removes
rows in the twin playlists only, never in the collection.

**Measured cost.** None driven; a design choice, put to Phillip on the card
as a question with this option recommended and taken.

**Closes when:** Phillip confirms it, or asks for `sync pair --rehearse` and
an app refusal without a matching one, a card of its own.
