---
title: Once the rotation removes an archived INBOX playlist, a pair no longer finds by it a landed row whose ISRC is only in its file
found: at the build of #2014, U1232, 2026-12-29.
issue: no
---

**The mechanism.** `landed_isrcs` finds a landed row by the live memberships of
the INBOX playlists the landing records name, so a row whose code is in its file
and not in the database is known by code only while that playlist stands. The
rotation now removes an archived one that another playlist holds whole, or after
its days. A pair still finds the row by the job that downloaded it, which is
asked by path, and by the database's own ISRC. What is left is a row brought by
another account playlist's landing, with no ISRC in the database, not yet in
the paired playlist. The same has held since U1217 for one merged away.

**Measured cost.** Read, not driven. The pair would list the track as one to
download, and the landing would then find it as a file already held.

**Closes when:** the pair reads such rows from the landing's record, as `outside`
reads those no INBOX playlist holds (U1239). Ledger only.
