---
title: A removed track of a landing that made no playlist of its own is never offered to delete review, since nothing left shows the landing stood
found: at the review of #1524, U1121, 2026-12-12.
issue: yes
---

**The mechanism.** `deletion.library`'s `_landing_stands` offers a landed row's
file once rekordbox deletes the row outright, but only while the landing still
stands. It stands when some landed row is held under the UUID the landing
recorded, or when every playlist the landing made is held. Before U1121 every
native landing made a batch playlist, so the second proof was always there. A
landing whose rows all went to their own homes makes no batch. When All
Favorites, its month or the label's year were already there, it makes no
playlist at all, and its record's `collection_landed` `playlists` is empty.
Once every row of such a landing is removed outright (rekordbox's Remove from
Collection), nothing tells the removal from a restore. Its files are kept, and
U1121's fix round counts the landing on the gate under `landings with no
playlist of their own, files kept` rather than as rolled back.

**Measured cost.** Driven at the review (a hearts pass into a month already
there, the row removed with the suite's outright removal, `delete review`):
`offered 0` on the branch, where the base offered the file. Each night sync
lands a few hearts into a month that is already there, so this is the common
path for favourites, and for label releases into years already held. The
files stay on the volume and the person trashes them by hand. No file is lost
and the gate no longer says rolled back.

**Closes when:** a landing that makes no playlist leaves a fact no older
database holds that survives its rows' removal, or Phillip chooses one, such
as a playlist per landing kept outside INBOX. Earns an issue (a workflow a DJ needs,
trashing a removed favourite's file, cannot finish through the tool).
