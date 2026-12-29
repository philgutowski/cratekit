---
title: crate inbox split makes an INBOX playlist for an account playlist that lives in a working folder
found: at the build of #2024, U1239, 2026-12-29.
issue: no
---

**The mechanism.** A landing asks the pair where an account playlist's rekordbox side sits, and one in a working folder gets no INBOX playlist. `crate inbox split BATCH --jobs JOB` asks no pair, so the playlists it makes of an old batch include one for such a playlist. R-3298 is the same verb not asking which INBOX playlist an account playlist has already. The older landing through the xml bridge asks no pair either.

**Measured cost.** Read, not driven. One extra INBOX playlist, only when a batch landed by hand is split. The next landing never joins it, and the rotation ages it out.

**Closes when:** the split reads where the playlist lives as a landing does, with R-3298. Ledger only.
