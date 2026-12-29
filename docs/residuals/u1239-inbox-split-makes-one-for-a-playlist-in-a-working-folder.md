---
title: crate inbox split and crate inbox refill do not ask whether an account playlist lives in a working folder
found: at the build and the review of #2024, U1239, 2026-12-29.
issue: no
---

**The mechanism.** A landing asks the pair where an account playlist's rekordbox side sits, and one in a working folder gets no INBOX playlist. `crate inbox split BATCH --jobs JOB` asks no pair, so the playlists it makes of an old batch include one for such a playlist (R-3298 is the same verb not asking which INBOX playlist there is already). `crate inbox refill --pass` finds no INBOX playlist on the landing's record, falls back to the account's name, and offers to fill a playlist of exactly that name a person made in INBOX by hand, as R-3301 says of a deleted one. A landing through the xml bridge asks no pair either.

**Measured cost.** The refill was driven at the review: it offered two adds, shown at its gate. The split was read, not driven: one extra INBOX playlist, which the next landing never joins and the rotation ages out.

**Closes when:** both verbs read where the playlist lives as a landing does. Ledger only.
