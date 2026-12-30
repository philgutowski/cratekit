---
title: An older rekordbox database put back is told by a number given out twice, never by a row that is missing
date: 2026-12-29
category: integration-issues
module: "src/cratekit/sync/pair_forget.py, src/cratekit/modules/outbound/pairs.py"
problem_type: integration_issue
component: playlist_pairs
root_cause: wrong_assumption
resolution_type: code_fix
severity: high
symptoms:
  - "A database copy put back by hand reads as the one last synced once it has counted past it, and sync pair plans tracks off the account"
  - "A brief asks for a membership the database holds in no form to be read as the sign of another database"
applies_when:
  - "Code remembers rekordbox rows and reads them again from a database that may have been replaced"
  - "A reader takes a row that is gone for a sign of anything but a removal"
  - "localUpdateCount alone decides whether a database went backward"
tags:
  - "rb-local-usn"
  - "localupdatecount"
  - "remove-from-playlist"
  - "restore"
  - "absence-as-evidence"
  - "r3308"
---

# An older database is told by a number given out twice

## What does not work

**A missing row.** Remove from Playlist deletes the `djmdSongPlaylist` row
outright: sitting 84 read neither row id in the table, live or flagged (A86,
`docs/cutover.md`). So a row in no form is what an ordinary removal leaves,
whoever put the row in, Cratekit's own session included.

**The update count alone.** It says an older copy only until the copy has
counted past the number remembered, which an evening of rekordbox can do.

## What does

rekordbox and Cratekit's writer stamp each row they change with
`localUpdateCount`, which only rises, so a database gives each number out once.
A row stamped at or below a count already read was therefore there at that
reading. An older copy gives the same numbers out again to other rows. Keep
which rows had the last numbers, and a row that has one and was not there says
the database is another. A person's removal stamps later numbers only.

## The traps

- **A deletion spends a number and leaves it on no row**, so what is kept has to
  reach the count, not the highest stamp in the table, or the numbers the last
  deletions took are never looked at.
- **One number can be on thousands of rows**, a renumbered playlist's or
  `repair numbers`' (3,362 at A240). Kept row by row it pushes out every number
  before it, and the copy is not told. It is kept with no row named.
- **Cut at a whole number.** A number kept with some of its rows left out reads
  the others as written elsewhere.
- **With rekordbox open** the count may be ahead of rows not yet written, so stop
  short of the last number a row holds.

## One row, brought back

A row whose name, number and time are all ones kept is the row it was, so what
it says was written by whoever wrote it then (R-3336, `playlist_pair.row_state`).
The value alone never says so, since a person may type it again, and **a
judgement kept without the row's state is that same mistake one sync later**:
the review of R-3336 drove it twice, once on the value brought back and once on
the one it replaced. Keep the state with the judgement and ask the row each time.
