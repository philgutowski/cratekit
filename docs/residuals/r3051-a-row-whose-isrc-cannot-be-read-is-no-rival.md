---
title: A match to a track Tidal lists with no title or artist counts as certain though another row of the playlist has an ISRC that could not be read
found: at the review of R-3051, #1867, 2026-12-24.
issue: no
---

**The mechanism.** `_certain` holds a match certain where no other row carries the ISRC. A row with none in rekordbox is asked of its file, and `pair_read.file_identity` answers the same empty string for a file with no ISRC and for one that is gone or on a volume not mounted, so such a row is read as carrying none. Placing nothing beside any row with no ISRC would leave the rule idle in most playlists that hold an older file.

**Measured cost.** Driven on fakes through `sync pair`: a first sync at 1, 2, 3, 4 with Tidal at 4, 2, 3, 1, 4 with no title and row 3's file gone, put rekordbox at 4, 2, 3, 1, as Tidal; `main` left 2, 3, 4, 1. The match of the row itself has always had the same blindness, and the place taken is Tidal's own, so no order made by a person was driven lost by it.

**Closes when:** the file's reader says a file it could not read apart from one with no ISRC. Ledger only.
