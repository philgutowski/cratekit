---
title: "A two sided sync's snapshot moves only when both sides were written, or a skipped side undoes the other side's removal"
date: 2026-10-10
category: integration-issues
module: src/cratekit/sync/pair_cli.py, src/cratekit/sync/pair_write.py, src/cratekit/modules/outbound/pairs.py
problem_type: integration_issue
component: sync_pair
severity: high
root_cause: wrong_assumption
resolution_type: code_fix
applies_when:
  - "A sync keeps two stores the same list and merges each against what it held at the last sync"
  - "One side of such a sync can be declined, skipped, fail part way, or be read short"
  - "A per side base is being recorded as soon as that side is written"
symptoms:
  - "A track removed on one side comes back on the next sync"
  - "A withheld or skipped track reads as an addition and beats a real removal"
related_components:
  - "account"
  - "rekordbox"
tags:
  - sync-pair
  - three-way-merge
  - snapshot
  - u130
---

# A two sided sync's snapshot moves only when both sides were written, or a skipped side undoes the other side's removal

## Context

U130's `crate sync pair` keeps an account playlist and a rekordbox playlist one
list. Each sync merges each side against what that side held at the last sync,
and an addition on either side beats a removal. The first build recorded each
side's snapshot as soon as that side was written, on the reasoning that a side
that was not written "has not changed" and keeps its old base.

## What went wrong

That reasoning holds for the side that was not written and breaks the merge as
a whole. The `/code-review` pass on the branch drove three cases to the same
end:

- A first sync with the account side skipped recorded the rekordbox base and no
  account base. The next sync read the missing account base as empty, so every
  account track counted as added, and a track the author had since removed in
  rekordbox was put back.
- A short account listing recorded an account base without the withheld track.
  When the provider served it again it read as added on the account and beat a
  rekordbox removal.
- Patching the first case with "owed removals", which kept a removed track in
  the other side's base, fixed membership. It still consumed an order change
  the skipped side never received.

## The rule

The snapshot moves only when the whole pair was written: both gates applied,
every write landed, and the account listed the whole playlist. Then both sides
are recorded together. Anything less records only the links the plan learned,
and leaves the snapshot where it was. The next sync then merges against the
same last sync, so every change either side made since is still a change, and
it finishes what the short sync did not. A first sync that did not finish is
still a first sync, which only adds.

Replaying from the old base is safe because the merge is a function of what
each side holds now. A side that was written holds the merged list, and those
tracks read as additions that both sides agree on or as removals both sides
agree on. The one case a replay cannot repair, a reorder that failed part way,
changes only order and is a residual.

## How to apply

- Do not record one side's base on its own. Record both, or record neither.
- Treat an incomplete read, such as a provider withholding tracks it counts, as
  an incomplete sync. Do not let the base learn from it, and do not offer the
  unseen tracks back as additions.
- Measure the base on every membership row, duplicates included. A re-add then
  means that none of the old rows survives, not that the first row changed.

## What a one sided write still tells (R-3025, 2026-12-24)

A write that skipped one side may not become the base, but its record is not
worth nothing. Laid over an earlier base that was whole, it moves a track both
sides held as it was made, or neither did, since on those the sides agreed; a
track one side alone held is a change still owed, and stays as the earlier base
has it (`sync/pair_stopped.left_on_both`).

It says what each side held and never its order. The first build took the order
too, and a rekordbox reorder made after a later sync was undone on both sides: the
record's order was one it had never sent, so the account read as reordered by a
person. Membership and order need their own bases (`pair_merge.Base.order`).

A track put back since such a write is told from one never touched only by the
provider's date, and that date is held to the one the write read, never to this machine's
clock (R-3037): a person's add seconds before the write reads as later than it where the
provider's clock is ahead. The write keeps each date it read, and its own adds have none.
A later date is a person's only where no write of ours made it: a sync that then adds such a
track itself, and records no snapshot, forgets the date kept for it before it asks. The first
build did not, and a track a person had taken off came back.

## The order has a later base of its own (R-3038, 2026-12-24)

Leaving the snapshot where it was is right for what each side held and wrong for who changed the
order. A sync that skips rekordbox sends its order to the account, so against the old snapshot the
account reads as reordered by a person from then on, and undoes every order made in rekordbox since.
So such a sync keeps the order it left on each side, and the side that led it, beside the snapshot
(`modules/outbound/pairs.OrderLeft`), and only the order rule reads it.

Two traps. The leader is part of it: the sides stand apart after a skip, and with neither changed
since, nothing else says which order is still owed. And every later write on that pair says it again
as soon as rekordbox is written, or an order that write put there reads as a person's at the next.

## A stop leaves an order as a skipped side does (R-3044, 2026-12-24)

A sync that stops moves no snapshot either, so what it wrote in rekordbox, or found on the account
and took, reads as a person's at the next. Its own order record helps only where an order was owed,
so the order is kept as soon as rekordbox is written, before the queue and the first account call.

Three traps. Where the stop wrote rekordbox, the account's side of its order is the order OWED, not
the one it began from: a person who puts the account in that order by hand has changed nothing, and an
order made in rekordbox since still leads. Where it skipped rekordbox it is the one it began from, as
nothing was brought to agree. And a record now stands beside every stopped pair, so the check for a pair
with nothing to write must set aside one that says no more than the snapshot, or it asks a gate over
nothing; one that still holds a track the snapshot lacks says more, or that track put back reads as moved.

And an order kept over R-3037's put back track is a fourth: the provider puts an added track last, so
one taken off and added back reads as a reorder that ends the stopped order. Beside a stopped write a
track the provider dates later than the kept order is left out of what is compared, but only where it
still stands after every older one: the first build left it out wherever it stood, and undid a person's move of it.
A stop with no kept order to read is judged by its own record or the snapshot, where it still counts.
