---
title: A DJ mix or radio show release of one recording is not told apart from the original when export set takes the earliest
found: at the build of #1650, U1163, 2026-12-21.
issue: no
---

**The mechanism.** `candidates.one_recording` groups exact releases by one
ISRC, or by the same artists, title, version and length, and `sole_exact`
takes the earliest release, then the lowest provider id. A compilation, DJ mix
or radio show episode that carries the original's ISRC and length is one of
the group, and is taken only when it is dated earlier than every other release
or none is dated. The card's evidence asks that such a release never be the
one picked; the case it named carried two ISRCs and still refuses.

**Measured cost.** Not driven: no fixture or recorded answer shows a mix
release dated before its original under one ISRC. The audio is the same
recording, so the playlist plays the right track under another album's name.

**Closes when:** the provider's album type (a compilation, a mix) is read onto
the candidate and a release of that type is taken only when no other release
of the recording is in the group. Ledger only.
