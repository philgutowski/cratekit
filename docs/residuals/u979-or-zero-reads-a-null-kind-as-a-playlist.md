---
title: Eleven spellings of a playlist row's kind in nine modules still read a NULL Attribute as an ordinary playlist
found: at the build of #1114, U979, 2026-11-30, the count corrected at its review round one.
issue: no
---

**The mechanism.** U979 gave a row's kind one reading, `rb_writer.playlist_kind`,
with `is_folder` and `is_plain_playlist` on it, so a row whose `Attribute` is
NULL is neither a folder nor a playlist, and moved the spellings that raised
(`rb_nodes` `is_folder` and `_plain_playlist`, `intake/native_plan.py`,
`intake/rotate.py`), the account mirror's own plain check and the mirror edit
rule's onto it. Eleven spellings in nine modules never raised, since each
falls back with `or 0` (or reads a raw column the same way), but that fallback
reads a NULL kind as 0, an ordinary playlist:

- `write/genre_favorites.py` 133, the genre's Favorites source, found by name.
- `write/playlist_pair.py` 94, `int(found[3] or 0)`.
- `favorites/placement.py` 76 and 414, the Favorites home's live playlists and its folder rank.
- `favorites/split.py` 423, `int(row[kind_at] or 0)`, after a write check.
- `sync/twins.py` 588 and 601, after a write check that passes the row as a live plain playlist.
- `sync/pair_discover.py` 190, `_attribute`, the pairing walk over the whole tree.
- `tagging/genre_set.py` 297, a named scope's kind.
- `intake/label_filing.py` 206 and `organize/rekordbox.py` 308, the kind said in words; the
  second is why one `organize` report lists a kindless top level row as a playlist under
  `yours` while the rotation leaves the same shape in INBOX as `no kind`, and a kindless
  top level row named WIP is listed as a playlist beside the fact that the library holds
  no WIP folder.

**Measured cost.** Not driven to a user facing cost. The five rows the live
library holds are soft deleted and nameless, so the finds by name never meet
them, and the whole table readers ask the removal marker first. A live row with
a NULL kind is the reach: at round one three producers were driven (the
binding's `create_playlist`, `create_playlist_folder` and `create_smart_playlist`
record 0, 1 and 4) and none produces it; rekordbox's own writes were not driven.

**Closes when:** each of the eleven reads `rb_writer.playlist_kind` or
`is_plain_playlist`, a NULL kind is named rather than taken as a playlist, and
each is driven with the row `tests/test_rb_writer_db.py` now seeds. Ledger only:
the reach is unmeasured, so it meets no part of the board bar.
