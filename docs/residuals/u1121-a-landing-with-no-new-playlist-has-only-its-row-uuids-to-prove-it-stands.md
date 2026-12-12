---
title: A landing that made no new playlist has only its rows' UUIDs to prove it stands, so a row removed outright from it is not offered to sync removed
found: at the build of #1524, U1121, 2026-12-12.
issue: no
---

**The mechanism.** `deletion.library`'s `_landing_stands` offers a landed row's
file once rekordbox deletes the row outright, but only while the landing still
stands. It holds when some landed row is still held under the UUID the landing
recorded, or when every playlist the landing made (`collection_landed`
`playlists`) is still held. Before U1121 every native landing made a new batch
playlist, so that second proof was always there. A landing whose rows all went
to their own homes now makes no batch. Its record names only the hearts' month
playlist or the label year playlists it made, and none when All Favorites, its
month and the year playlists were already there. If every row of such a landing
is then removed outright, neither proof holds. The landing reads as rolled
back and `sync removed` offers none of its files.

**Measured cost.** Not driven to a removal. Reading the code, the files are
kept rather than offered for the Trash, which is the safe direction: the
module's own docstring says keeping a file costs nothing. It needs every row of
the landing removed outright, and no new playlist made.

**Closes when:** a landing that makes no new playlist records another fact no
older database holds, or the proof accepts the landing's sequence alone.
Ledger only.
