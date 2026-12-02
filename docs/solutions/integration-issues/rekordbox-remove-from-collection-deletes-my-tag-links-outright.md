---
title: rekordbox's Remove from Collection deletes a removed track's My Tag link outright and leaves the My Tag value row
date: 2026-12-02
category: integration-issues
module: "src/cratekit/core/rb_removal.py, src/cratekit/core/rb_tables.py, src/cratekit/core/rb_writer.py"
problem_type: integration_issue
component: database
root_cause: incorrect_assumption
resolution_type: documentation_update
severity: high
symptoms:
  - "A disliked vox or dyn track is kept by every removal, named by a table rekordbox's removal was never measured on"
  - "content_references refuses a track because djmdSongMyTag names it"
applies_when:
  - "A removal is to take out a track that carries a My Tag link (vox, dyn or any other value)"
  - "Code decides what to do with djmdSongMyTag rows when their content row goes"
  - "Code deletes a membership already marked rb_local_deleted along with its removed track"
tags:
  - "remove-from-collection"
  - "a252"
  - "djmdsongmytag"
  - "my-tag"
  - "vox"
  - "soft-delete"
  - "usn"
  - "trackno"
  - "orphan-artist"
---

# rekordbox's Remove from Collection deletes a My Tag link outright

## What was measured

At sitting 115 (2026-12-02) one landed throwaway, Super Simple Songs, Twinkle
Twinkle Little Star, analysed, carrying one `vox` My Tag link and four live
playlist memberships and one membership already marked removed, was selected
alone and taken out with Remove from Collection in rekordbox 7.2.20. Dated
copies of the database were taken with `crate backup run` before and after,
with rekordbox and its agent gone each time, and compared table by table
through `read_only_copy`, every table keyed by its primary key. A phone's
`crate swipe apply` ran between the copies; every row it wrote was told apart
by content ID from `crate swipe verdicts` and by its `rb_local_usn` and time.

## The shape

- **djmdContent:** the row is deleted outright, no `rb_local_deleted` marker.
  The 7,404 rows already soft deleted stayed. No other content row's title
  changed.
- **djmdSongMyTag:** the track's one link (its `MyTagID` the `vox` value) is
  **deleted outright**. It is not marked `rb_local_deleted`, and no other link
  is touched. No row of the table carried the marker before or after.
- **djmdMyTag:** the `vox` value row is untouched in every column,
  `rb_local_usn` and `updated_at` included. Its links went from 2,402 to 2,409
  (the phone apply's eight added, the throwaway's one deleted).
- **djmdSongPlaylist:** the four live memberships are deleted outright. **A
  membership already marked `rb_local_deleted` (TrackNo 0) is left in place,
  unchanged, now naming no content row.** In each playlist with live members
  after the removed one, every such member is lowered by one, as A197 and
  A202 found, and **each playlist takes its own count**: the six rows moved in
  one playlist took `rb_local_usn` 3056217 and the six in the next 3056218,
  each set with `updated_at` at the removal's time. Rows marked removed at
  TrackNo 0 are not moved.
- **djmdPlaylist:** the five playlists the track was in are untouched in every
  column; the two it held alone are left empty.
- **contentFile and djmdMixerParam:** the track's five contentFile rows
  (artwork and the four analysis files) and its one mixer row are deleted
  outright. The artwork and analysis files are gone from the volume; the
  audio file is still there.
- **djmdAlbum:** the album only the track named is deleted outright, and so is
  an album that was already named by nothing before the session.
- **djmdArtist:** **no row is deleted.** The artist only the track named stays
  live, named by nothing, and so does an artist already named by nothing
  before. This differs from A178 (a live orphan artist swept at a removal) and
  A185 (the artist only the track named deleted), both on 7.2.19.
- **agentRegistry:** `localUpdateCount` ends at the last renumbered
  playlist's count, 3056218. Its `int_1` moved but its `updated_at` did not:
  rekordbox writes the count without touching the row's time.
- **Unchanged:** every other table, cues, history, the cloud and sync tables,
  `djmdProperty`, `uuidIDMap`, `djmdSongTagList`. No tombstone row anywhere.
- **Not the removal:** in the same session, before the removal, rekordbox gave
  every live root playlist (18 rows, one made by Cratekit that morning) a
  single `rb_local_usn` and a new `updated_at`, every other column unchanged.
  Its cause is not measured.

## How to apply

A writer imitating the removal adds `djmdSongMyTag` to the tables it deletes
from outright, deleting every live link naming the track and leaving the
`djmdMyTag` value rows alone. Whether a link already marked `rb_local_deleted`
(this product's own untagging writes one, R-2277) is deleted or left was not
measured; a marked membership was left, so leaving a marked link is the
reading that matches. Each renumbered playlist takes its own count, rising
in the order rekordbox writes them, and the last equals `localUpdateCount`
after. U1051 (#1321) carries this into the removal as `REMOVAL_LINK_TABLES`,
beside `COLLECTION_REMOVAL_TABLES` and admitted apart by `unlinks`, since a
marked link is left where every other table's rows all go; the binding's
`DjmdContent.MyTags` relationship nulls a left link's `ContentID` when the
content row is deleted, so the removal sets it empty before the delete.

**Still unmeasured:** a track carrying a marked My Tag link, two My Tag links,
a `dyn` link, and why the artist sweep did not run on 7.2.20. The removal as
measured on 7.2.19, and everything else still unmeasured, is in
`rekordbox-remove-from-collection-deletes-outright.md`.
