---
title: A track an earlier landing listed but never put in the INBOX playlist reads as taken off by hand
found: at the build of #1999, U1217, 2026-12-29.
issue: no
---

**The mechanism.** A landing that joins an INBOX playlist leaves off a row an earlier job of the playlist listed and the playlist does not hold (`account_playlists.Earlier`). The job says which rows it called missing, never which of them arrived, so a track that failed to download then, and reached the library later through another playlist or by hand, reads the same as one a person took off. A file the landing itself brings is always added, so only a track landed by another route is left off.

**Measured cost.** One track missing from the INBOX playlist, named in the landing's warning with why. `crate inbox refill --pass` or `--jobs` adds it.

**Closes when:** a landing's record says which rows of an account playlist it left out, so the next one can tell a track never held from one taken off. Ledger only.
