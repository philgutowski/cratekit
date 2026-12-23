---
title: A playlist write's version tag rides with the read it came from, and a move to the front lands the same either way of counting
date: 2026-11-05
category: integration-issues
module: src/cratekit/modules/outbound/tidal_account.py
problem_type: integration_issue
component: tooling
severity: high
root_cause: wrong_api
resolution_type: code_fix
tags: [outbound, order, playlist, tidalapi, etag, 412, read-lag, sync-pair, u220, u231, u255, u270, reparse, hold, pending, batch, u1201, stale-count]
applies_when:
  - "Anything moves, removes or adds tracks on a playlist on the streaming account"
  - "A write on the account is answered 412, or its read back does not show it"
---

# A playlist write's version tag rides with the read it came from, and a move to the front lands the same either way of counting

## Problem

Sitting 62's live `crate sync pair` added six tracks to a paired playlist and
then put it in order. The first move was answered 412 by the provider; each
continue of the run then made one move, which landed, and refused on its read
back, which still showed the playlist as it was before the move. The refusal
stopped every later pair.

## What the client does that is not visible from the adapter

- Every write on a `UserPlaylist` (add, move, remove) sends
  `If-None-Match: <etag>` with the tag of the object's LAST read, and the
  provider answers a tag that is not the playlist's current one with 412,
  changing nothing. Despite the header's name it is used as a precondition.
- `Playlist.tracks` overwrites the object's tag with the tracks response's own,
  and leaves its length (`num_tracks`) as the open parsed it.
  So a move by position carries the tag of the very reading its positions came
  from. That is the protection, not a bug: a reading the provider has moved on
  from, a lagging one, is refused instead of moving the wrong track. Refreshing
  the tag from a separate GET of the playlist would strip it.
- The client reads the playlist again after each write, for the next tag.

## What the adapter does (U220)

1. **A 412 is "read again", never "send again".** It changed nothing, so the
   playlist is opened and read afresh and the moves planned from that reading,
   a bounded number of times. Any other failure of a move is raised, since a
   move that reached the provider and then timed out, sent again, moves
   whatever now stands at that position.
2. **A read back equal to the playlist before the move lags the move.** It is
   read again after a pause, bounded, and nothing is resent. A read back that
   is neither before nor after refuses at once.
3. **The first reading must agree with what is known**: what the same command's
   adds and removals left (compared as the tracks held, since where an added
   track lands is the provider's), or a reading the caller passes as `expect`.
4. **Every move goes to the front.** A move to an earlier position lands there
   whether the provider counts the target before the track is taken out or
   after; a move to the length does not, and one provider in the brief lands it
   one short. So the longest standing tail of the asked order is kept and the
   tracks before it are moved to position zero, the last first.
5. **At most one move per asked track from a reading.** Each move to the front
   grows the kept tail by one, so a reading that needs more is refused as
   `no-progress`. The mutation table's planner that kept no tail moved the
   playlist until its run was killed; a write loop on an account wants a bound
   even where the arithmetic says it ends.

## Changed by U231, after Sitting 86

Sitting 86 measured the provider's reads lagging its moves for minutes, and
reads 3 seconds apart serving two or three different orders 28 minutes after
the moves. The read back after every move (points 1 and 2 above) then spent
four readings on 41 moves and stopped 32 of 65 orders whose moves had all
landed, at 5,794 calls against a forecast of 4,142. So:

- **The moves are planned from one judged reading and sent with no read back
  between them.** Each move's position comes from that reading with the
  moves before it applied. Whether the order landed is one judged reading
  after a settle window (`settled_order`), taken once every pair of the run
  is written.
- **A 412 is now "send the same move again"**, after a pause, once the
  playlist is opened again for its current tag, at most three times a move.
  It changed nothing, and planning afresh from a reading that lags would
  plan from the wrong order.
- **The client reads the playlist after every write it sends**
  (`UserPlaylist._reparse`, a GET of the playlist for its next tag). The
  adapter never asks for it and the provider counts it: the forecast counts
  one per add chunk, removal request and move (`pair_calls.REPARSE`).
- **A move sent blind is not sent again from a reading that has not been
  agreed.** The write marks and carries a `moving` step before the first
  move, and a write that keeps no record (its plan could not be held) sends
  no order at all, since nothing would tell the next sync its moves went; a
  continue of the run only reads the order, and a later plan holds the pair
  until the account shows the order the moves leave, or two readings at
  least five minutes apart agree. When every move was accepted, an agreed
  reading on their path short of their end is still a lag and stays held:
  moving from it would scramble the playlist. When a write stopped part way,
  an agreed reading on the path is finished from, as U225 finishes a stopped
  write, so a lag that outlasts the five minutes and agrees with itself
  would have the rest of the moves sent by position from it: the one
  remaining exposure, recorded as a residual.

## Changed by U255, adds through a held playlist

An add sends the object's tag and puts the track at the object's length,
`num_tracks`, which only the open and the client's read after a write set.
So for an add the rule above runs the other way: **the tag must come from
the same answer as the length**, and a tracks read must not touch the
object an add is sent through. After a tracks read the object carries one
answer's tag and another's length, and a write landing between the two was
driven accepted at the stale position, the add put before it (U255's round
one review). The rule above, that a write by position carries the tag of
the reading its positions came from, is for a move or a removal.

- `TidalAccount` holds, per playlist, the object its membership read
  opened, and adds through it, so an add costs the POST and the client's
  read after it rather than a fresh open of two GETs as well (4,003
  requests for 1,000 adds became 2,003, measured on the real client over a
  counting transport).
- `_membership` reads the tracks through `copy.copy` of the opened object,
  and holds the opened object only once that read has succeeded. The copy
  shares nothing the tracks read writes back (round two, on client 0.8.11).
- Any failed add drops the hold; the one retry a write has (`WRITE_RETRIES`)
  opens the playlist again, on the open's own retry, and sends the add once
  more, with no pause of its own. Every other open goes through `_playlist`,
  which drops the hold first, so an object another member wrote through is
  never reused.
- The client's read after each write (point three of U231 above) is now
  what the next add relies on for its tag and its position.

## Changed by U270, the export adds through `add_tracks`

`export playlist` no longer adds through the held playlist. The driver hands
its worker a hundred items at a time and the worker sends the tracks the
playlist lacks in one `add_tracks`, which opens the playlist afresh, so
every batch carries the tag and the length of an open made just before it
and a person's write between two batches is read rather than met with a
412. The first batch to a recorded playlist costs five GETs, one tracks
read and one POST however many tracks it carries, and each batch after it
in the same run three GETs and one POST. `add_to_playlist` and its held object, above, have no caller in
`src` after U270; the rules about them stand for whatever calls them next.

`add_tracks` now follows U255's rule on a failed attempt: it drops the
object and the retry opens the playlist afresh. Before, it retried on the
same object, and a POST that landed with its read after refused left that
object's tag stale, so the retry was driven refused 412 with the whole
batch on the playlist and the batch failed (U270's review). On a fresh
object the retry is skipped as duplicates and the answer is read back.

The export records a track as `added` only once the answer, or the
adapter's one read back, names it. A later read of the playlist is never
taken as that answer: recording the rows sent before the request and
settling them on the next read was built and taken out at the review,
because the read cannot tell a landed add from the same track a person
added by hand, and a prune would then take theirs off. A stop between the
request and the record therefore still leaves the landed tracks unrecorded,
a batch where it was one track (R-1543).

The adapter's own read back, which settles an answer naming part of a
chunk, has the same blind spot and is kept, since it is the read Phillip's
answer named: a track a person adds by hand while an export runs, if a later
batch of the same run sends it, is skipped as a duplicate, found by the read
back and recorded as the export's. `main` did the same a track at a time;
U270 files it rather than closing it.

## Changed by U1201, a declared count that stays low

A sitting saw the provider declare the count a playlist held between a
removal and the additions after it, 8 where both reads served 58, for over an
hour. A count and its tracks are therefore not one fact:

- **A read longer than its count is a stale count.** Nothing hidden makes one.
  `_positions` tells it from a shorter one, which alone advises taking off what
  this account cannot play.
- **A read shorter than its count is a hidden track or a stale read.** Two
  hours later the halves had swapped: 58 declared, and both reads served the 8
  from before the additions, eight readings running, while a read from offset 8
  served the other 50. A short read still writes nothing by position, and the
  pair's plan tells the two apart (below).
- **The two reads agreeing is not proof.** They agreed on the stale 8. What
  this run's own writes left is what an order over a low count is held to.
- **A low count also ends the walks early.** The paged walk ended on a page
  short by one hidden track past the total, and the unpaged walk at its first
  page, which can hold a low count exactly and read as the whole playlist.
  Both now go on once more was read than was declared.
- **A set that matches proves positions only from a base that held its
  count.** Reads never show a hidden track, so `writes_left` is kept only when
  the reading the writes began from held exactly its declared count, and an
  order needs every reading alike besides. A track the reads hide, put on by
  someone else after that reading, is still unseen. A removal still refuses.
- **Over a stale count a 412 stops the order.** The right count is what would
  say the playlist is the one that was read, so the same move is not sent again.
- **A page the unpaged walk refuses gives its tag back.** The object must carry
  the tag of the tracks answered, or the next write by position is a 412.

## Changed by R-2926, a stale read told from a withheld track

- **Tracks served past the end are not enough.** The offset counts a withheld
  track, so past one in the middle it serves the listing's own last tracks
  again. Only tracks the listing does not hold, in its order, are proof
  (`listing.read_is_stale`).
- **The unpaged walk joined the two halves.** With the start served stale and
  fewer tracks after it than it held, the walk's next page began on the last
  track read and filled the declared count, so a list of two moments read as
  whole and was planned from. It now stops where the window's first page ended
  short at the same place, since no page size cut either.
- **A longer playlist hides the gap in its middle.** A stale start of 8 on 250
  tracks lists 8, then tracks 100 on, and asking past the last one shows
  nothing. Each page that ended short is asked, not the listing's end.
- **One track new at the very front looks the same as a withheld first track**
  from every later offset, so it still reads as withheld.

## Changed by R-2943, two halves joined past a full page or by the unpaged read alone

- **One track back proves only that track.** A start from before a change can end
  on the track that stands there now, its middle different, and the walk then
  joined it to the current tail and filled the count. The unpaged walk first asks
  from the second track, which must serve the rest of its first answer again.
- **A full page has no short end to ask past.** `read_is_stale` asks each full page
  of a short listing from its second track. Nothing is hidden inside a full page,
  so the answer must match place by place, and a track put first shows there.
- **Where the two reads differ at the first track alone, nothing is joined.** No
  later offset tells which first track is the old one.
- **A stale start can be exactly as long as a stale count**, and then a first
  answer refused reads as the whole playlist. One whose tracks do not lead into the
  next ones is handed back a track short, so the judge holds it as a lag; one
  refused on another version tag is kept whole, whatever its tracks, since the
  later page may be the old one.
- **The walk keeps its own offsets**, one before each page's end, since a paged
  read of the same offset can be the one that lags.

## Changed by R-2942, a stale read as long as its count

- **A count proves nothing after a swap.** A write that adds as many tracks as it
  takes off leaves the old start as long as the new count, both reads alike, so the
  listing read as whole and a sync pair undid its own last sync on both sides.
- **The pair's own record says which listing to doubt.** Every pair of a run that
  writes gets a new `synced`, so recency alone would ask about every playlist of the
  next pass. A listing equal to what the last write left needs no asking; one that is
  not, within six hours of it, is asked for once more from offset 1
  (`listing.start_is_stale`), or on a long playlist from where it first differs,
  since an addition goes to the end, and must be answered its own rows from there on.
- **A held read's moment is its own field's.** `sync removed` renews the entry's
  `read_at` and keeps the pair's field, so the pair's read carries its own.
- **What it cannot see:** a swap of the first track alone, a read stale from offset 1
  as well, and a stale read equal to what the last write left, which hides a person's
  later edit. The version tag might tell all three; A297 has not read one yet.

## Changed by R-2964, a first track alone

- **No later offset can tell it, so the record holds it.** For the same six hours a
  listing that is what the last write left but for its first track leaves the pair
  out, an old read and a person's own swap alike (`pair_held.opening_alone`). It is
  judged on the listing, not on a read, so it costs nothing and holds where the
  count is short too, but not where a track that write left is now missing from the
  listing.
- **A new track put at the front is not that shape:** without it the rest is the
  whole list the write left, and a read from offset 1 already tells it. Nor is one
  with the old first track moved further down, a person's change the review drove.
- **The read is asked past the first track.** Where the first track and one past the
  first page both differ, it starts at the later one, since the page from offset 1
  agrees with an old list there.

## Still unmeasured

How long the provider's reads lag its writes, so the pauses (1, 2 and 4
seconds) are a bound, not a fit; whether its tracks endpoint and its playlist
endpoint issue the same tag, which since U255 no add depends on; where it
lands a move to the length. The attended card U220 filed measures them.

U255 leaves these open, for its own attended card: how often the client's
read after an add serves a tag the next add is refused on (for moves, 24 of
359 in Sitting 86), whether an add on a stale tag is always refused rather
than accepted at a stale length (one live add was answered 412, the U147
mirror build in `docs/cutover.md`, but a refusal every time is not
measured), and whether a folder move moves a playlist's tag.
