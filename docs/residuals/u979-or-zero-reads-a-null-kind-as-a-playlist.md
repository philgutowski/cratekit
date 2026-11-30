---
title: Six spellings of a playlist row's kind still read a NULL Attribute as an ordinary playlist
found: at the build of #1114, U979, 2026-11-30.
issue: no
---

**The mechanism.** U979 gave a row's kind one reading, `rb_writer.playlist_kind`,
with `is_folder` and `is_plain_playlist` on it, so a row whose `Attribute` is
NULL is neither a folder nor a playlist, and moved the spellings that raised
(`rb_nodes` `is_folder` and `_plain_playlist`, `intake/native_plan.py`,
`intake/rotate.py`) and the account mirror's own plain check onto it. Six
spellings outside the card's key files never raised, since each falls back
with `or 0`, but that fallback reads a NULL kind as 0, an ordinary playlist:
`write/genre_favorites.py` (the genre's Favorites source, found by name),
`favorites/placement.py` (the Favorites home's live playlists, found by name,
and its folder rank), `tagging/genre_set.py` (a named scope's kind),
`sync/pair_discover.py` (`_attribute`, the pairing walk over the whole tree),
`intake/label_filing.py` and `organize/rekordbox.py` (the kind said in words).

**Measured cost.** Not driven. The five rows the live library holds are soft
deleted and nameless, so the four that find a row by name never meet them, and
pair_discover's walk reads the tree's live rows; a live row with a NULL kind is
the reach, and no producer of one was driven (one candidate, rekordbox's own
writes, was read at sitting 109 only as the five soft deleted rows). Where one
exists, the cost is a node of unknown kind taken as a playlist by a path that
writes, the case the card's fourth requirement names.

**Closes when:** each of the six reads `rb_writer.playlist_kind` or
`is_plain_playlist`, a NULL kind is named rather than taken as a playlist, and
each is driven with the row `tests/test_rb_writer_db.py` now seeds. Ledger only:
the reach is unmeasured, so it meets no part of the board bar.
