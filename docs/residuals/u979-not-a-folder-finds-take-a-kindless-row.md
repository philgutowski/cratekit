---
title: The finds that ask only whether a row is not a folder take a live kindless row as the playlist they want
found: at the review of #1114, U979, round one, 2026-11-30.
issue: no
---

**The mechanism.** `is_folder` now answers False on a row whose `Attribute` is
NULL, where it raised before, so a find that asks only "not a folder" takes a
live kindless row of the name it wants. Driven at round one on a disposable
database with such a row named as the batch under INBOX: `rb_writer.ensure_playlist`
returns it, `native._batch_playlist_row` returns it by name and by id,
`set_playlist._named_playlist_row` returns it as found, `native_plan.live_inbox_named`
and `native_plan._live_child` answer True, and `trees._live_playlists` lists it.
The same shape, not driven: `refill.py` 297 and 357, `set_playlist.py` 681 and
1100, `genre_favorites.py` 559, `export/set_cli.py` 395 and `tagging/second.py` 192;
and `write/tree_read.py` `read_tree`, lines 61 to 64, takes every child of a genre
folder as a sub with no kind asked at all, the reader behind `crate adopt move`.

**Measured cost.** None written, since U979's fix round two. Round two drove
`crate adopt move` over a library whose `Unsorted` sub was a live kindless row:
`trees._live_playlists` handed it to `rb_nodes.remove_memberships`, which soft
deleted a membership from it under a clean exit, where `main` stopped on the
TypeError. Both membership write seams, `add_memberships` and `remove_memberships`,
now refuse a kindless row by name before any read, and `move_playlist_node` and
`remove_playlist_node` refuse it as before, so a plan that took one stops at the
write with a named `whitelist-violation`. What is left is when the stop comes:
three of these are plan time checks, so a refusal that would belong before the
gate comes at the write. The reach is unmeasured: no producer of a live kindless
row was found among three driven, and rekordbox's own writes were not driven.

**Closes when:** each find asks `is_plain_playlist` where it wants a playlist,
or names a kindless row at plan time, each driven with a live kindless row.
Ledger only: both write seams refuse the row, so nothing is written, and the
reach is unmeasured.
