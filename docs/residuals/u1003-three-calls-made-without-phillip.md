---
title: Three calls U1003 made without Phillip, a phone paired before caps marks, an unpaired phone id is uncapped, Liked and Disliked sit at the root
found: at the build of #1168, U1003, 2026-12-01.
issue: no
---

**The mechanism.** The brief left three things open, and the conservative call
was taken for each. A phone paired before this card carries no cap, and
`store.read_context` reads it as `mark`, so its dislikes stop removing until
`crate swipe phones --cap PHONE remove` says otherwise; the other way would
let a phone remove without anyone saying so. An answer from a phone id that no
pairing holds can only come from `crate swipe record` on the Mac, run by the
library's owner, so no cap weakens it and the library's setting alone decides;
this is also what keeps every existing swipe test unchanged, as the brief
requires. Liked and Disliked are made at the playlist root, outside every tree
Cratekit owns, so no tree's convergence reads them.

**Measured cost.** None driven: each is the behaviour the tests in
`tests/test_swipe_settings.py` hold. A DJ who paired a phone before this card
sees its dislikes mark instead of remove until the cap is set.

**Closes when:** Phillip confirms or reverses any of the three. Ledger only.
