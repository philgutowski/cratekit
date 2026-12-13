---
title: A landing that made no playlist of its own still keeps a removed track's file, until Phillip chooses between keeping the files and a marker
found: at the build of #1533, R-2699, 2026-12-13.
issue: no
---

**The mechanism.** Since U1121 a landing whose every row goes to a home already there (All Favorites and its month, a label's year) makes no batch playlist. `deletion.library.landed_absences` offers a landing's absent rows only while `_landing_stands`: one of its rows held under its recorded UUID, or every playlist it made. Driven on the fixture at #1533, such a landing writes the content row, its memberships (All Favorites, the month, INBOX / Analyze), an artist or genre row only when it mints one, and the update count, and never the playlist rows it joins. rekordbox's Remove from Collection deletes all of those (A178, A185, A252), an orphan genre at the next launch, so once every row is gone no fact in the database tells the removal from a restore to before the landing. The files are kept and counted as `landings with no playlist of their own, files kept`.

**Measured cost.** A track removed that way keeps its file on the volume until it is trashed by hand; nothing is lost and the review says so on its gate. A restore to before the same landing reads the same and keeps its file too, pinned by `tests/test_intake_land_homed_native.py`.

**Closes when:** Phillip answers the question on #1533. Keeping the files (recommended, taken) closes it as it stands. A marker playlist per such landing, kept outside INBOX, or a later landing recording which earlier landings it found standing, is a new card. Ledger only: the files are kept, so no data is at risk.
