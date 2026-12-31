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
provider's clock is ahead. The write keeps each date it read. Its own adds were not in that list,
so theirs is taken from the list it reads back after them (R-3045), where it makes one. That list
may be older than the add, so a date no later than any still known there before it is not kept, one
forgotten since included; a date no record ever held cannot be told that way.
A later date is a person's only where no write of ours made it: a sync that then adds such a
track itself, and records no snapshot, forgets the date kept for it before it asks. The first
build did not, and a track a person had taken off came back.

The snapshot's own dates have the same trap with no stop at all (R-3046, 2026-12-24). A sync that skips
one side moves no snapshot, so the date it holds of a track that sync then adds itself is older than the
add's, and the add reads as a person's. So does one of a sync of both sides that raised. The date is
moved just before the request, and only the date: what each side held stays, or the removal still owed
on the other side is lost.

The first build forgot the date, and the review showed what that costs: with none to hold a later one to, a
track a person then put back on Tidal was taken off, which had been kept. Failing by keeping had become
failing by deleting. The date is replaced instead by the latest moment the add can be dated, this
machine's clock and ten minutes. That clock is no stand in for the date, and it does for a bound: an own
add dated past it comes back, as before, and a person's inside it is still taken off, as is one the snapshot never had a date for.

The bound is only for what the account did not say (R-3059, 2026-12-24). The client's add reads the playlist
again inside the same call, and that answer carries when its last track was added, by the account's own clock:
later than the one before the add, it dates the add with no request more, and it takes the place of the ten
minutes. It is the playlist's date and not the track's, and no sitting has compared the two, so a minute is held over
it. A date no later is a playlist served from before the add, and says nothing. Nor does a later one beside a count
short of what is known to be there: served from between a person's add and ours, it is the person's date, and ours
would then read as put back. Where Tidal refused a track, or the add's first request is known to have put nothing
there, the date held before goes back. A date so held is not the account's, and the snapshot says which are (`added_own`):
R-3045 holds a later add to the latest date the account gave, and the minute over this one hid an add made inside it.

A track the snapshot never held has no date there to move (R-3057, 2026-12-24). It is on one side with no base, which is
what a person's addition looks like, so what tells them apart must be kept by the write that added it: the row it was,
and when the provider answered. The run's own steps cannot hold that, since a run that ends whole lets them go, a side
skipped at its gate or not. It stands beside the snapshot and the next snapshot replaces it. The provider's date is held to
that answer with no minutes over it: too tight brings a track back, too loose takes a person's away.

Taken off on the provider instead (R-3067, 2026-12-25), nothing on either side carries a date: what tells it is a track missing
from a list, and a list from before the add lacks it too, letter for letter. So the list has to be proven later than the
add. A second read of each page from the second place on does that for every place but the first, and there the order the
last write left says whether the track could stand unseen. A list of one track or none has no second place, so it proves
nothing, however long after the add: a person may have taken all off and put the track back alone. Expecting the list the last write left is not enough by
itself: a later write that also skipped rekordbox leaves a list without the track, which an old one equals. And the row
is told by its membership id, never by its track, since a person who adds the track again leaves the same track there.

The order the last write left does not say where a person moved the track since (R-3093, 2026-12-25). Moved first with the
first track taken off, and the list from before the add served, the plan is given the same nine answers as where the
track was taken off and the list is right. No rule on those answers can keep the one row and take out the other, so for the
six hours an old list was allowed for, the pair waits, whatever else the list shows. A track on it dated after the add was tried as proof that the list is later, and
is none: an old first page can be joined to the tracks after it as they stand now, from a hundred places up, repeats counted,
or by two reads from the start of different ages.
Another add of the same write is no such proof: a write stamps all it added at one moment, and may have sent them in several requests.

A run continued writes the plan its gates showed, so the check before the write has the same question of every track that
plan takes off (R-3065, 2026-12-25): still listed, is it a removal that never landed or a person's put back? What the
playlist holds is the same list either way where the track was last on it, since the provider puts one back last. Only the
provider's date tells, later than the one the plan read. Put back last from elsewhere on the list, it reads as a reorder, which refused
already, but only until the run has sent a move, since its order is not read after that. So a fixture that takes off its first
track and stops before the order shows no defect.

## The order has a later base of its own (R-3038, 2026-12-24)

Leaving the snapshot where it was is right for what each side held and wrong for who changed the
order. A sync that skips rekordbox sends its order to the account, so against the old snapshot the
account reads as reordered by a person from then on, and undoes every order made in rekordbox since.
So such a sync keeps the order it left on each side, and the side that led it, beside the snapshot
(`modules/outbound/pairs.OrderLeft`), and only the order rule reads it.

Two traps. The leader is part of it: the sides stand apart after a skip, and with neither changed
since, nothing else says which order is still owed. And every later write on that pair says it again
as soon as rekordbox is written, or an order that write put there reads as a person's at the next.

Where that sync finished an earlier stop's moves, the kept order is not enough (R-3041): the provider
serves older orders for hours, and against it each reads as a person's. So each way the account is
known to have gone since the snapshot is kept on the pair itself (`Pair.order_ways`), an order on one
is nobody's edit, and what a plan finishes from it is the order that sync left, never the stop's own.
Kept inside the order left, that history was wiped by whichever write came next for another reason:
a second stop, or a sync skipped before the first. What is known of the past belongs beside the
record of the last write, never in it.

An old list says as little of one track as of the order (R-3042 beside it): judged by where that list
has a track not read, one the finished moves had carried is said to be moved by a person, and leads
over an order made since. So once those moves are finished, such a track is judged by the order they
left, never by a list from before it.

The sync that finishes them has the same trap, and there the list is right (R-3060): between the order
kept before and that list lie the stop's own moves, so a track they carried reads as moved by a person.
Such a track is asked first whether those moves alone, no more of them than may have been sent, put it
beside the tracks that read where it stands (`pair_stopped.began_before`). If so it is judged where they
began, never as unmoved outright: a person may have moved it before the stop, and the moves then began
from there. Asking that of each track alone was the defect of the first two builds: with two not read and
one moved by a person, the other can stand on the way and be the one that reads as moved against the older
order, so clearing it lost the move. All of them are asked of together, whichever were moved, and of every
stop back to the order last kept; if those moves do not explain it whole, all are judged as with no stop.

Since each stop keeps an order too (R-3044), "the order last kept" is two things. A track is judged from
where the moves later than the last record began, but every stop since the snapshot must be explained: a
stop's own record is the list it read, and a person's move made just before it, of a track that did not
read, can look there like nobody's. Bounding both by that record lost such a move in the merge of the two.
After a sync that finished with a side skipped, R-3049's rule is asked instead, and this one is not.

That explains only a list those moves alone leave, so one track a person moved since had every track not
read judged as with no stop, and one nobody moved led again (R-3074). Where by the fewest moves none of
them was moved from ANY order the last stop's moves can have left, the question is asked of that order in
place of the list. A track a person moved alone always was moved from the order the account did stand in,
so its move is not let go of unless others are moved past it after. Three nearer rules each lost a
person's move, driven through the verb: asking whether ANY of those orders explains the track undid 19 of
48 single moves; clearing each track alone lost the move of one of two not read; and asking the last stop
alone lost one made between two stops. The second passed this rule's own tests and fell to the ones R-3060
had brought: two changes to one function are to be run against each other's tests before either lands.

Those two only take a move away from a person. The other half (R-3096): where the tracks that read stand
as the moves left them and one that does not read is elsewhere, a person moved it, though the fewest moves
against the older order say nothing did. An order from before the snapshot, which no record knows, shows
the same. The first build put one on both sides; the second marked the record as told from one list and
let the next list unsay it, and the review still drove one through: a skipped sync in between took the old
order, and the record was spent. A doubt carried forward is lost at the first step that acts on it. Time
settles it instead, before anything is kept: no order from before the snapshot is served once that is six
hours old (`pair_held.LATELY`), and sooner nothing is kept. An order made and undone since, with no sync
between, is still taken for a person's, a residual. The mark stays for an order a person made and
put back since (`pairs.Unseen.by_stop`), let go of as soon as one list has the track back. Two more traps, each found by random histories and by an older test. Where the sync
that finds it sends the rest of the order, the stopped order is what stands on the account, and would lead
as the person's; the order is kept once before the account is asked, so that is told from the plan, not
from where the list ended. And a track an earlier sync had said was moved, put back since, is off that way too.

The older rule had that first trap as well (R-3137): a move truly a person's, read right from the list,
is kept by the very sync whose order then undoes it, and the stopped order leads in its name. What was
moved is true of the list and no longer of the account. So once the order is sent and read back, a track it
has where the stopped order was taking it is not kept as moved. The plan alone
knows which tracks it placed so and which it left where the person put them, so it says. A move from before
the stop, which the stopped order was made around, was first kept as the exception, over two review rounds and a
mark in the stop's own record. By the time it merged R-3108 had settled that a move a sync took leads over no
order made in rekordbox since, and replaying histories with all tracks read showed the exception never alone right
and at times alone wrong. That replay is the check to write first: it needs no rule to say which end is right.

What was known of the past was at first held against a person for good, so putting Tidal back as it had
stood was undone days later. It lapses (R-3061): past the six hours a list may be old, two readings
agreeing make such an order a person's. The trap is what the hours count from. Not the time beside the
last order kept, which every skipped sync moves on, so a pair synced hourly would never be past it. And
not a sync that only found the order there: after a second stop, an old list shows the first one's order
finished while Tidal stands half way through the second's moves, and six hours later that half done order
would lead. So the hours count from moves sent and read back alone (`OrderLeft.finished_at`), and a sync
that finds the account in an order it had left, sending no move, ends them, or the order the account
never left would read as a person's. Within those hours no list proves its own age. An add does not, being answered over
whatever list was read, nor does an order never known before, since a snapshot lets go of every order
from before it: each was built, and the review drove a half done order into rekordbox through it.

Such an add hides the true order too (R-3086). It lands last on the order the account really holds, and
the write keeps the list it was answered with, so that order with the track in it was one never known,
and two readings made it a person's. Which of the two the account stands in the write cannot tell, so it
keeps the list's order as the one left and says the other beside it, with its own additions last
(`OrderLeft.may_stand`). Only the order last kept is said so, or those a stop's moves can have left:
every other order known is from before the add, and a list with the track in one of those is a person's.
The trap is keeping that doubt once it is over. Said first among the orders the account is known to have
stood in, it stood until a whole sync, and undid a person who put that order back after an add over a
right list. A list that holds the track is from after the add, and in none of the orders in doubt it
ends it. Asked instead whether it shows the order kept, one short of the track that tells two orders
apart ended it wrongly, and one a person had since put in a third order never did.

Moves sent beside the add do not settle it (R-3123), though read back they seem to: planned from that old
list, they are read back in one as old. The trap is what they made of the order really there. The adapter
sends a move by its place in the list it read and names no track, so there it moves whatever stands at that
place: each order in doubt is taken through the same places (`pair_stopped.carried`), never through the same
tracks. A later sync over the same old list asks for that track again, which is there already and stays where
it is, so said as last it is once more an order nobody knows. That holds where the first add left no doubt
too, and there the order kept differs from the old list in that track's place alone, so it must be held
against the list with the track in it. But where a person took it off since, it does land last, so both
are said: the first build said the old place alone, and the review drove an order nobody made into
rekordbox through it. Nor may only a list holding the track end the doubt: with the track off both sides
none ever comes, and an order a person made days later was undone, so a list six hours younger than every
move sent, the bound R-3084 gives below, ends it too. Asked instead by when the order was finished, which an
add with no moves may leave unsaid, it undid the order once R-3084 landed beside it. And a reading kept from
before the moves ends nothing they left, though it holds a track added earlier. Moves sent with no track
added leave the same doubt and are not said.

Where a stop's moves can have left the account is lost sooner than that add (R-3124). Two syncs that
skipped the account over the same old list agree on it, and the second keeps it as the order the account
was left in, so the add after them named that list's order and none of the stop's. What is known of a
stop is said again by each sync that learns nothing more (`OrderLeft.stop_left`), never only by the first,
until the add takes it over. And the doubt then ends one order at a time: a list with the track in it that
shows the account in one of them tells it is in none of the rest. Carried past a list that proves itself,
the doubt undid a person's order: one read six hours after the last move, or in the order those moves end in
where the account never stood before, is right, so it ends there and not at the add.

Past those six hours a list does prove its age (R-3084), or a stop whose every move had landed, finished
by a sync that sent none, would never start the hours at all. One asked for six hours after the last move ANY write sent
is from after them all, whatever orders the account ever stood in. Three traps in that bound. A stop
recorded when its first move went, not its last, and a long order is sent over hours. A sync that
finished and moved the account leaves no stop, so the bound is kept with the order (`OrderLeft.sent_at`),
even where a later list ends the hours. And the list's age counts from when it was asked for, not from
the write, since a gate may be answered hours after its plan.

A stop's own moves have the same trap at their other end (R-3085, 2026-12-25). A list in the order
they leave was taken for their landing, since nothing serves an order before it was made. An order
Tidal had stood in earlier and was moved back from is served by any lag, and taking it ended the stop
with Tidal half way. The snapshot is what forgot that earlier order, so each one now says what it lets
go of (`Pair.ways_before`), and the write says beside its moves whether their end is one of those.
Where every move was accepted no list is needed: the account stands there. Three things the first
version missed, each found by driving it: the end is what the moves really leave, not the plan's order,
which may name a track Tidal refused; an earlier stop's own record is the only place that says which
orders its moves left, so the snapshot has to take them from there too; and a wait keeps the pair from
being recorded, so an order a person makes meanwhile has to be told by what the wait itself read.

And the same list can be older than one of the order's own tracks (R-3143, 2026-12-27). It was read as
the landing with that track not listed yet, so the track went out of rekordbox as well. The order the
moves leave was compared only where Tidal had held all of it, so each earlier order is now held against
the rest of it too, and the tracks the list lacks have to be the ones Tidal lacked then. Lacking one it
held, the list is from after it was taken off. What the plan itself read counts as such an order: nothing
else keeps one a person made on Tidal just before the write that added the track.

With no stop behind the pair an add over an old list hides the true order at once, no second reading
being asked (R-3126), and there naming the order is not enough. The add's sync took the old list for
a person's order, so it also kept the wrong leader. Judged from that record with only the order put
right, an order a person had made on the account, still owed to rekordbox, would be undone by the
list from before it. So the whole record the add replaced is kept beside the new one
(`OrderLeft.before`), and where a list holding the added track shows the account in its order the
next plan is judged from it alone. A list without that track is from before the add and shows that
order whichever way the add landed: taken as a sign too, in the first build, it had moves planned
from an old list where nothing was wrong. Nor is one list that holds it enough to move anything:
from between the add and an order a person made since it reads just the same, so the pair is held
until a second reading minutes later agrees. That lapses six hours after the add, and is not said
where the record was already that old when the add was asked for, since the list was then no old
one. "The whole record" binds every rule that reads who moved what: one written later judged a track
with no title from the add's own record, and had the old order lead again, so a plan hands that one
the pair as it judges it (`pair_plan._as_judged`).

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

The merge with R-3042 showed a fifth, older than it. Where the ONLY thing moved on the account is a track
added back or one not read, the rest still stands where the stop began, not in the order owed, so judged
by that owed order the whole of it reads as a person's and undoes one made in rekordbox. The rest is held
against where the stop began first, and that stop's own leader then still leads. Two rules for setting a
track aside, each right alone, owe a test of the plan with nothing but such a track moved.

The last such track is the stop's own add (R-3076). Whether it landed is not known, so it was set aside
too, and a person's move of it alone was lost. Not knowing whether it landed is not knowing nothing: an
add lands last, so where no move was sent, one standing before a track that write READ there was moved,
and leads over that stop's own leader. Not before just any track of the write's start, which holds its
other adds, nor before one dated as late as the add: those come after it by themselves. And only where
the provider dates the add from about that write: the first build read a list from before the last whole
sync, served again with the track in it from another time, as the person's move.

## A place not read is not a place unmoved (R-3042, 2026-12-24)

A track the listing gave no title for still has a place there, and that place may be a person's move the
sync could not take. Kept as it stands it reads as unmoved from then on, and the move is lost; keeping no
order at all loses every order made since instead. So such a track is kept with the order it was last
known to stand in and whether it had been moved (`pairs.Unseen`), apart from the order of the rest.

Whether it moved is told from the tracks beside it, and two readings of that are both needed
(`pair_merge.moved_among`). Against an order only people changed since, the fewest moves are the answer,
or a track others were moved past undoes the next order. Against one our own write reordered since, that
hides a move, since the change it explains by a move of the rest was ours: there it is put back only
where every such explanation agrees, and never where it stands just as that write left it.

A move is between two tracks, and is taken only once a sync read both. The first build dropped a moved
track as soon as it read itself, and the move was lost where the one it had passed was then the one not
read. So a track newly not read is judged by where the moved ones were last known to stand, not where
they were left. The other way about, a moved track that reads while none it passed does has changed nothing
among the tracks that read, and leading for it then undid an order made in rekordbox for no gain.

Where a later sync stopped with its order still owed (R-3049), who leads and what is left to finish are two
questions, and the kept move answers the first alone. Folded into what ends the stopped order it leaves that order
half done.

A stopped write's own moves are nobody's, and both ends must know it. A second write that starts on the
order they left, compared with the order from before them, read a track nobody touched as moved, and the first build then led for it. So the
track is judged where that write found it, and stands moved now only in an order the moves it is known to
have landed, and the one that may have, can leave (`StoppedWrite.ways`). Whether the account stands
anywhere on the moves' path does not answer it: a person can put a track back where a move never sent
would have left it. Nor is one off that path judged from where the write was taking it: a track put back
then reads as moved away from there. It was moved only if it was from every one of them, the order known
before the write and each its moves can have left. The record is also written again by every later stop,
so one that says moved says it as of then: the plan asks whether the track stood moved where the write it
finishes began.

A stop keeps this for itself too (R-3073): before its first move it writes down what it could not read, so
the record is there with no skipped sync before it. It was read only while that was the one stop since the
snapshot, since a second one's record is judged from where the first one's moves left the rest, and it said a
track nobody touched was moved.

After several stops in a row (R-3102) two things are asked. A stop keeps a move an earlier one knew of while
the whole list stands as that one's own moves can have left it, or a move of ours past the track reads as the
person having put it back. And the record alone does not lead: it can name a track nobody moved, where the
last move is not known to have landed and another track was moved since. So the plan walks the stops in turn
and asks for one that found the track moved from EVERY order the one before it can have left. Reading the
record as enough led for such a track in one of the first 48 random histories. The same walk says which
orders the person made on Tidal: rekordbox put as any of the stops found it or left it is no disagreement.

The plan comes to such a move by two ways, and both must ask this. Where the first stop left rekordbox out,
the second's record reads as one a later sync kept while still finishing the first, and that way led by the
record alone: the review found it undoing an order the person had made on both sides. And of two tracks not
read, the one the record does not name as moved is asked of the walk too, or our own moves name it.

Leading is only ever by the order the last stop owes, so a move that order does not hold must not lead: it
undoes the order made last in rekordbox and gives the person nothing for it. Once any stop has sent moves,
the orders owed after it put a track not read back where they had it (R-3049). So the walk counts a move
found while nothing had been sent, and lets go of a track found moved again after. The review found the
first shape; the second led back to where the person had FIRST put the track, and a stop that sent none
between two that did hid the first from a build that asked only the stop just before.

A kept move is a reason to lead only while the two sides disagree about it. The first build led for one the
person had since made in rekordbox too, and rewrote both sides, which already agreed, to the stopped order;
and for one of a track the same sync was taking off. So it is judged over the tracks both sides still hold,
and not at all where rekordbox stands as Tidal does or did. That is asked of the tracks the stopped write
found on Tidal, or its own add, which lands last, reads as the disagreement.

The same holds with a skipped sync before the stop (R-3104), where "both sides still hold" needs a second
look. A skipped rekordbox may never have taken a track Tidal holds, and a move past that one alone is still a
person's. The first build left out every track rekordbox does not hold now, and dropped that move. So there
only a track of the merge's base that rekordbox no longer holds is left out. That is not quite what the sync
takes off: one also put back on Tidal since is kept.

And with a skipped sync after the stop (R-3148), where the order last kept is no longer the one the stop
found. Three things that were one there come apart. The skipped sync may have moved Tidal itself, so "as
the stop found it" is read off the stop's own start, less the tracks that stop added, which its record
counts as found. A person may have moved Tidal since, maybe last of all, so neither that nor what is gone
is asked once our own moves cannot account for where Tidal stands: the move leads unless the two sides agree
in every track both hold. What accounts for it is asked by key and over every track Tidal lists: one added
since, or served as another release, is in no order kept, and a track moved past it alone reads as not
moved where it is left out. And what the track passed is told where the stop found it, since the skipped
sync's moves may have taken it past others. The first build missed all three, the next two the added and the
swapped track, and the card's own histories passed them all.

## A track the merge cannot read still has a place (R-3043, 2026-12-24)

A track the account lists with no title is left out of the merge and does not hold the snapshot
back, so what the merge does with its row is recorded as if both sides agreed on it. Left behind its
neighbour in rekordbox while the account's order led, it stood in two places, and the next sync that
could read it took rekordbox's. So where the account leads, its listed place is handed to the merge
(`pair_merge.Side.listed`), to place a row and nothing else.

The trap is that the account leads by default when neither side changed. A person's move of it in
rekordbox is never sent while it does not read, so the sides stand apart on it at the snapshot, and
taking the account's place then undoes that move at the very next sync. A disagreement at the
snapshot is a place still owed to the account, and only a move on the account since outranks it.

A first sync has no snapshot, so nothing is owed and every such row goes where the account lists it
(R-3051). There, and for a release the service swapped in, an ISRC is what names the row, and it
names a recording, not a track. So it places a row only where one listed track and one row carry it.
A new release of a track the service withdrew is held to where the record keeps a withdrawn one,
last: listed last, it has not moved, and rekordbox's place stands. So is the same release back last
(R-3072), where nothing else the record holds moved, the last whole sync's record and a skipped sync's
since both read. Leaving its row out of what the merge is given was not enough: the merge puts a row the
account's order lacks straight behind its neighbour, so one first in rekordbox went ahead of a track new
at the front of Tidal, and once it read that order was sent there. It goes behind such a track instead,
as it does when every track reads. The first build held it for one sync only. The snapshot that sync took listed the track again, so the
next read rekordbox's place for it as one a person gave, still owed, and a track put first on Tidal then
ended second. A snapshot says where the sides stood and never whose place it was, so the pair now
records which tracks came back so (`pairs.Pair.returned`). Not in `kept_off`, which would keep one a
person then takes off Tidal. That mark at first did two jobs and undid places a person gave in four
ways. Keeping a new track ahead of the row needs no memory: it holds for every row left where rekordbox
has it. Letting a later move on Tidal carry the row along is right only where nobody placed it, so the
mark is taken only where Tidal's order led, follows the track to a new release, and goes at any doubt:
the row moved since any order known for rekordbox, a skipped sync's and a stopped one's among them, or
replaced by a new row.
A row held because its track had not moved needs the same check before
the write as one placed: a track moved after the plan is then recorded where rekordbox never put it.

A skipped sync's kept order needs the row said in it as well (R-3099, `pairs.OrderLeft.returned`). It
keeps which side led, and with nothing moved that is the account by default, which nobody chose: once
the track read, that leader sent its row to the end. Keeping rekordbox as the leader instead was the
obvious fix and was wrong. A leader speaks for the whole order, so every other place the sides differ on
went with it, and a track both sides had gained, first on the account, ended last. So the account still
leads and only the named rows stay. Nor is the snapshot's order what such a row is held against from then on:
a sync that skipped rekordbox may have moved another returned track on the account itself, and that
move of ours read as a person's.

Which tracks the service withdrew has to be said there too (R-3151). Only the snapshot said it, so
one a skipped sync was the first to miss was still at its old place in the record, and listed last again it
read as moved there. Naming each such row looked enough and undid a person's move twice over. A track
moved on the account, that move not yet in rekordbox, and then withdrawn has no place on the account to show
it by; and where a person reordered the others, that order leads. So one is named only where nothing on the
account has moved since the snapshot, now or in the order the last skipped sync kept, and one off the
account by then and not named is not known, or the second skipped sync forgets what the first knew. One the
catalogue could not answer for is in doubt, and takes the others' names with it: of two listed again the
other way about, the one named alone would stand by an order the other is no part of.
And the next sync holds none beside a track the snapshot has, the skipped sync did not see and the account
lists again: a person may have taken that one off and put it where it stands. Not one the snapshot itself says the
service withdrew, unless a row held is one a skipped sync was the first to miss, or the two change places.

Where a row stays is a question about every row, not the one before it. Put straight behind its
neighbour in rekordbox it went wherever that neighbour stood on the account, so a last track nobody had
moved ended second behind one new on both sides. A row that reads is put where the fewest of the rows held
at the last sync stand on the wrong side of it (`pair_plan._least_apart`), one new since not counted.
And a place is worth holding only while it is still the one the last whole sync left. A skipped sync can carry
such a row off itself while the track does not read, and naming it then held it where only our own write
had put it. Judged by what that one write moved, the next skipped sync, which moved nothing, named it again,
and of two rows the one not carried was placed by the one that was. So none is named once rekordbox's rows
stand in another order than at the snapshot (`pair_write._left_in_place`).

A stop after such a sync does not end that (R-3150, `pair_plan._held_beside`). Its order has the track last
on the account only because nobody had placed it, and the sync that finished the stop took that order to
rekordbox. Reading the record afresh beside a stop is wrong: a stop's own moves may be what put a track where
the record has it, and a person's order was undone so. Only a row named before the stop stays, and only
while the account lists its track where the stop can have left it, a move that may be the track's or
another's read as the track's. The list
as it stands now is not enough to tell: a person may have moved the track, or taken one off, and put it back
last. Every list a sync read since, one that left the pair out among them (`Pair.order_ways`,
`Pair.readings`), says so where any did; what no sync read between is on no record.

The trap is a row matched afresh that the snapshot knew as another. A track removed from the
collection and imported again is a new row, so read by its row the snapshot shows nothing owed for
it, and the first build undid the place a person had given it. The second read the gone row as the
track its old link named, and was wrong twice: a row can hold the links of several releases, and a
duplicate kept beside the deleted row is then the same track twice. Which row stands for which is
not in the record, so where one the snapshot held is gone, a row matched since is left where it is.

That alone lasted one sync (R-3070, 2026-12-25). A sync that skips a side records the new row's link and
moves no snapshot, so at the next the row counts as one a past sync linked, and the snapshot still shows
nothing owed: the test for a new row was the link, and the link is written first. Where the old row stays in
the collection its link stands, and the new row reads as no track's in every snapshot after. So what the
snapshot can no longer say once the row is gone, it says at the time instead (`Pair.owed`), by the track,
never by the row. The first build read it off the order the skipped sync kept, which holds the new row, and
the review undid that: a row the sides had agreed on, imported again, stands last because rekordbox puts it
there, so standing apart after the replacement says nothing of whose place it is.

A row put in for one left in the collection was no track in a past order for every other question too, so
a person's move of it in rekordbox was no change of the order there, and Tidal's undid it with every track
reading (R-3113, 2026-12-26). Who changed the order is now asked of the rows as the tracks they are matched
to today (`pair_plan._put_in_for`), in the snapshot and in the order a skipped sync kept. That is not the
reading of a gone row by its link that went wrong before: the row is in the playlist now, its match is
certain, its track has one release, and the row the link names did not stand beside it.

Which tracks a side held stayed read by the link, so such a row taken out, or its track off Tidal, was read
as added on the other side and came back (R-3195, 2026-12-28). It is read as its track there too now
(`pair_plan._stood_for`), a gone row as well, by its own ISRC and never by the link alone: only where one side
lacks the track and no other row of the snapshot or the playlist, nor track of Tidal's list, carries its ISRC.
The review found the hole in that: a row whose ISRC is in its file alone, with the file missing, carries none
to compare, and its duplicate taken out took the track off Tidal. So a row whose ISRC cannot be read may be
the one (`pair_read.says_no_isrc`), unless it was linked to a track of its own at that sync. Asked of the links
as they stand, that let the same removal through again: a sync that skips a side records links and moves no
snapshot, so a link says whose row it is now. Only one to a track the snapshot had on the account counts.

The third time it was a WAV cut short or saved again without its tags, which opens and shows no ISRC. All three were
one fault: whose row it was at the last sync was worked out from what the ISRCs and links say today. So the pair
now writes it down (`pairs.Pair.matched`): every row read as each track's, each kept while it stands in the playlist,
with its collection row's UUID, and a removal is read only where one is named alone. EVERY ROW AND NOT THE CHOSEN ONE,
or the row the sync did not choose is forgotten as its file changes. It is begun only from the row the link names, since
a record made up from an unknown start is the same guess, and a sync that stops or skips a side adds to it, since what it
read is not read again. The guards on today's ISRCs stay: the record only narrows them. The lesson is to record a past
fact when it is known and never to infer it later from facts that can change.

The two readings are kept apart (`Base.order`), since the one
for the order needs to know whose order the snapshot holds and this one does not. When a row was added,
removed or put back is keyed by the same reading, or the later of two changes is weighed for no track.

The trap in it was that seeing the row in the snapshot shows the sides apart, and a snapshot does not say
whose order that is. It is rekordbox's where rekordbox led and that order never crosses. It is Tidal's, never
taken, where a track did not read. And rekordbox may stand as a sync wrote it, one that stopped, was served
short or skipped a side, with no snapshot taken. Each undid an order made on Tidal that the blind reading had
let through. The first fix looked for the doubt in what the record lacked, no place owed and no order kept,
and the review found four ways that lacked both and were in doubt. So the pair says the certainty instead
(`pairs.Pair.order_told`): set with the snapshot where the sides stand alike or rekordbox's order led with
every track read, and taken off before a sync writes rekordbox. A record without it is read as before. Record
what is known, and let its absence mean not known. A row never replaced has that defect still.

Where that row is itself replaced, it is in no playlist to be matched, and the link names neither it nor the
one there now, so a place given with the second replacement was no change of order again (R-3196, 2026-12-28).
Its match is known while it is there and never after, so the pair's record keeps it (`pairs.Pair.matched`), and a
gone row is read by what was said of it and never by the link. That record does not say how the match was
made, so the row has to carry its track's ISRC still, and one deleted from the collection has none to show.
So the snapshot says that too (`pairs.Pair.put_in`, R-3320, 2026-12-29): the rows put in for another whose
match was certain as it was taken, which stands where the row, or the one its link named, has left the
collection. The linked row itself is never among them, since a file merely imported again reads the same as
one a person put in its place (R-3112), and nor is a gone row read so where the new one stands behind every
row of that sync, where rekordbox puts an import.
A name is good only beside the link it was taken with: a sync that skips a side records links and moves no
snapshot, so where the record names the linked row and the snapshot does not hold it, the link may be that
sync's, and a row the collection lost would be read by a rule for one that stayed. The name is not dropped
for that, since it is also what stops a removal being read off the wrong row (R-3195): the reader asks.

Reading an order as unchanged is not free either. Where the account's order is never written, a sync with
nothing to write still moves the snapshot when a row was replaced, and beside a track that does not read that
snapshot takes in a place given to the track on Tidal that rekordbox never had. The review found it lost for
good, so there the gone row is still read as none.

## Where two sides stand says nothing of whose place it is (R-3053, 2026-12-24)

After a skipped sync the sides stand apart by design, so that same disagreement is no longer a place
owed to the account: it is one only where rekordbox's order led. Taken for one everywhere, a place a
person gave such a track on the account was undone. So the kept order says which rows' places in
rekordbox the account is still owed (`pairs.OrderLeft.owed`), and each later write that keeps an order
says it again, or the word is lost at the second skip.

Four traps. What one plan follows is not what is owed: the first build let a plan that followed every
row, or guessed where one not listed stands, clear the record too, and as that sync skipped rekordbox the
place was forgotten though nothing had taken it. Nor is which of two rows that traded places was moved: the
plan has to pick one, and a record of that pick settles the other's place for good. A track that read at the skipped sync may not at the next, so it is said of every row and
not of the unread ones alone. And not knowing, a record from before this or a stop that sent moves, is
kept apart from knowing that nothing is owed (None and an empty list), and is judged as it was.

A stop with nothing left to finish knows as much as a skipped sync does (R-3079). It stays on record
until a whole sync, so "a stopped write is on record" is not "its order is being finished", and read as
that it left every sync after the stop not knowing. What the stop kept before it asked the account
anything says what was owed then, and holds where its moves cannot be why a track stands where it does: a
half done move carries a track the merge cannot read past others, and the place that leaves it in is
nobody's. Which places those are is read off the moves it recorded, one other track at a time (R-3116),
not by comparing whole places: a person who then moves a third track gives the first a place no move
passed through, and it is still behind the one a move put before it. The sync
that passes a stop which sent none is to place the row by it as well as say it (R-3118): where that sync is whole it moves the
snapshot with the row where rekordbox had it, and the next reads the sides standing apart as a place still owed.

What is owed was read only while the track did not read (R-3114, 2026-12-26). Once it did, the kept order
was asked who had led, and the account had, by default: a place given to a track no merge reads moves
neither side's order. So a row still owed is held where it stands once its track reads, as R-3099 holds
one, and each sync that skips a side goes on saying so.

Two traps, both found by the review. Whether anyone moved something on the account since was first asked of
the snapshot and the last kept order alone, and a move one skipped sync read and the next saw put back is in
neither, so a person's last order there was undone. It is asked of the orders the syncs since found
(`Pair.order_ways`, which leaves out a list served short and keeps the last forty), a way our own write
took it left out. And the account's order written for such a row
carried a track that does not read along with it, since one of those stays behind the track it follows:
rekordbox then followed it to a place nobody gave it. It now stays behind the one before that, but where two such
rows change places and it follows the second.

And rekordbox standing where the snapshot has it does not mean the snapshot is the last word (R-3115). A
person can put it back there, and a skipped sync that order led has then moved the others on the account
around a track it could not read. Asked whether rekordbox had changed, the plan judged by a snapshot whose
sides agree. But the kept order names every row that stands on another side of any, so one is held only where
a track that reads is between, or one of two that stand apart on each other alone.

Nor is a sync that finishes the stopped order one that knows nothing (R-3117, 2026-12-26). Where it puts each row and
what is owed are two questions: the stopped order answers the first, and what the stop kept still answers the second.
Asked as one, the plan said not known, and as each write that keeps an order replaces the last, a plain second try that
stopped the same way wiped what the first had known. A record written again by every later write must be handed on by
every kind of plan, or the one that has no use for it is the one that loses it.

## The order owed one side is not the order owed the other (R-3052, 2026-12-24)

A write that stops after skipping rekordbox records the order it owed the account, and a sync that
finishes it reads that for the account's own. For a track the listing gave no title for it is the
wrong order to place its row by: on the account such a track stays behind whichever one it follows,
while a row a person put in rekordbox between the two belongs before it. The first build read it, and
a fuzz found that row lost. So the stop also records the order it owed rekordbox's rows
(`pair_stopped.ROW_ORDER`), which only that plan could judge, and a finish puts them there.

The trap after that is a row put just before such a track since the stop. Nothing on the account says
where it goes, since no sync has sent it, so it is read from rekordbox, and it has to pass every other
track beside it that does not read, one with no row among them.

The same row is lost with no stop at all (R-3081): a sync that finished, rekordbox skipped, added it last
and sent no order. Where the account's order led that sync the kept order says the add is ours and not a
person's, since rekordbox's place is then owed only for a row the account did not list. Where
rekordbox's led, it is owed for every row the sides stood apart on, a person's add among them.

Four traps, each found by the review and each a place a build undid. What rekordbox had is not
what the skipped sync decided: the account's order, leading it, can have put the row behind that track
already, so a row is owed its place only where that sync's own order has it elsewhere than the add left
it. The row must pass no unread track rekordbox has ahead of it. And right in rekordbox alone is
not done: the snapshot then has the sides apart on a pair of tracks, reads the unread one as the one
moved, and takes it along at the row's next move, so the order is written on the account too. That
write moves no track that reads, so finished as a stopped order it sends nothing and leaves the sides
apart after all: stopped before its first move it is planned again from the kept order.

That kept order is from before the stopped sync's own adds (R-3132, 2026-12-26). A row it added beside the
first is in rekordbox's list there, not in the account's, and is not said to be owed anything, so it stood
between the first and the unread track and both lost their place. The stop's own record has what is missing:
the account as read back after the adds, and the order it owed. A row in the first and not in the kept order is
its own add; one a person added on the account is in both. That holds only until another sync keeps an order: a row
that one lacks may have been taken off by a person, and put back since it stands where they put it.

The rule was then asked only beside a track not read, so one that read again by the next sync undid it
(R-3133): merged as any other, with the account's order leading as the add left it. What is owed is the
row's, not the unread track's, so it is asked beside whichever track the add left the row just behind,
as the kept order lists them and not as they read now. A track that read then is none of those, since
the skipped sync would have written its order, so one put there since is a person's move. And the
kept order's rekordbox is not always a person's: a sync served a list without the row puts it where it
can, and read as the place a person gave it that guess moved the row past a track they had put there.

Nor does it take a skipped side (R-3131): any sync that adds such a row last records the sides apart
the same way, so it sends that order with the add, whichever side leads. One that skips rekordbox does
not, since the place it keeps as owed is what the next one reads. The kept order of a stop says nothing
of a row that stop was adding itself, so there its place is read from the stopped write's own order.

An order written there then ties the two together: the unread track keeps its place behind the row
(R-1264), so a person who moves the row in rekordbox, with a stop or with none, takes the track along on
the account, where a row merely added last had not. Whether the row was put there by us or always stood
there is not in either order, and changing the rule for both changed fourteen ends other tests hold. So
the pair keeps which rows an order of ours put before such a track (`pairs.Pair.put_before`).

"Last" was the wrong word for where the add left the row (R-3130): the same sync may move it up the
list, and the unread track, kept behind the one it follows, then stands before it mid list. The kept
order is read after those moves, so the row is one nobody moved where it stands as that order has it,
by the fewest moves that explain the listing now (`pair_merge.moved_among`). Asking that no track have
changed sides with it is too strict, since another moved past it is no move of the row. And the unread
track is asked the same: one a person put between two such rows stays there, so neither row passes it.
One that moved and passed none of those rows says nothing of them.

The kept order is no measure for either question once a list was served short, or a skipped sync found
an unread track moved: it then holds a move nobody took as where the track stands, or a guess at where
one not listed does. Judging from where each was last known to stand (`pairs.Unseen`) was tried and
failed four ways at the second review: a row added after the move, a track put back, a move of the row
itself, and a listing without the row that was passed. So the wider rule holds only where the list is
whole and the kept order names no track it could not place, and elsewhere R-3081's stands as it was,
for a row still last. Where a record cannot say who moved what, narrow the rule, do not infer more.

## And a move of it is a change of the account's order (R-3054, 2026-12-24)

Who changed the order was told from the tracks that read, so a move of one that does not, alone, was no
change, and rekordbox reordered beside it led and undid it. The plan tells the merge of such a move
(`pair_merge.Side.reordered`), measured against what the last sync left, its own moves in it.

Two traps. A plan decides who leads before either gate is answered, so it cannot treat a sync that will
skip a side otherwise. And once a fact is judged against the snapshot, a sync with nothing to write must
still move the snapshot when that fact changed: `pair_screen._settled` set an unread track's place aside
since no merge read it, and a move already matched in rekordbox would have read as new at every later sync.

It first led only over an order made in rekordbox since the last sync, never over one that sync left
owed, on the ground that rekordbox had not changed. But the move is measured against what that sync left,
so it is the later of the two, as a move of a track that reads is (R-3110). The trap is an old list served
again: such a track carries no date, so its place in one reads as a move, and the first build let it undo
the order in rekordbox. So the move leads only where the tracks stand as in no order Tidal is known to have
had since the snapshot. A six hour limit on that question was wrong: the reading is new by then, but a sync
that read an old list had kept it as the order it left, so the true list after it read as the move. How old
a reading may be says nothing of how old the order it is measured against is.

The plan is held while its gates wait, so the check before the write has to judge the same move
again (R-3111). It asks the plan's own functions and the merge of the list it has just read
(`pair_plan.unread_move_leads`), with what the plan knew of the tracks held beside it
(`pair_model.UnreadMove`). The first build held the answer to half of it, whether such a move would
have Tidal's order lead, as the plan found the pair. Another sync may skip a side while the gate waits
and change that answer both ways, so who leads is asked of the record as it stands at the check. It also
asked only of keys no release of which reads, and an unread release listed first places its row's key. A later
trim then gave the merge the record with the unread tracks in it, and it read an order still owed that
no plan would: whatever a plan leaves out of a merge, one asked again must leave out too. Three cards that landed
beside it each gave a plan one more thing to read (R-3070, R-3096, R-3110), and each time git merged the
text or nearly so while the check went on asking the old question. So the plan and the check share the
functions that answer it (`pair_plan.counted_move`, `pair_plan._stood_in`), and a random history is held to
one rule: the check refuses exactly where a plan made at that moment would be led by Tidal.

## And one a sync took is not one to keep (R-3108, 2026-12-26)

R-3042 kept a track not read as moved since the sync could not know of the move. Once the account's order
leads a sync, the order that sync keeps says where every track listed stands, the moved one too. Kept as
moved too, the move led again over an order made in rekordbox after it (R-3108), and a later move on the
account was judged against the place from before it (R-3109). So what a sync keeps of a track it could not
read depends on what led it, not only on what it could read.

Three traps. Counting is not leading: where rekordbox's order was still owed it leads all the same, no write
took the move, and it must be kept. And one fact had two readers. The kept move also says a row is owed no
place in rekordbox, so letting go of it gave a row half of an order nobody made. The two are kept apart
now, `OrderLeft.unseen` for where a row is placed and `may_lead` for who leads, and only the second lets go.
It took hundreds of random histories to show it once: every script of the finding ended right without it.
And a move let go is judged next from the order kept as it was let go, so where a stopped write is in hand,
what that write left on the account read as a later move. What may lead is therefore held within what is
kept, and by both ways a track is kept there: said to be moved, or named with another that changed places
with it, neither said to be the one moved. The first review found one way and the second the other.

## And a side a sync wrote says what the sync took out, never that a person did (R-3281, 2026-12-29)

A sync that skips the account takes a row out of rekordbox for a track a person took off the account. The snapshot
stays, so the next plan finds that row gone since and reads the sync's own removal as a person's. The provider's date
saved the track only where the snapshot held an earlier one, and it holds none of a track the last whole sync put on
the account itself, which the next one dates. So the sync says which rows it takes out, before the commit
(`Pair.rows_out`), with when it read the list that lacked them: a later date is a person's put back, whatever the
snapshot dated. That moment and never the commit's, since a track put back between the two is a person's as well.

What is so kept is about one absence, and the first review found three ways it outlived it, each losing a removal a
person made. A write refused before its commit took nothing out, so the note is unsaid where the block raises, by what the
database then holds. A row a person put back is dropped from it at the next sync, or the next removal is read as the sync's.
And a row the sync itself put in again is no person's addition: it is kept with that row's own membership, so taken off
the account once more it goes, and taken out of rekordbox it counts from then. A row put in and taken out by hand between two
syncs, the same one or another of the track's recording, leaves a removed membership the snapshot never held, whose moment
is that person's.

## And a row left without its track is remembered as left, or the next match gives the track back (R-3384, 2026-12-30)

One of two files of a recording is read as the track and the other as a row with none. The first goes with the track, and the
snapshot then holds the other as a row the account never had, so the next sync matched it anew and put the track back. No
snapshot of the two sides can say otherwise, since neither side holds the track: the pair's record keeps the membership left,
by its track (`Pair.files_left`), and `pair_plan._left_alone` reads it with no track until a person changes something, which
is a new membership, another ISRC, or the recording listed on the account again. A row with no track is never taken out by the
merge, so the mark can only keep a track off the account and never a row out of rekordbox.

Two releases of one recording need the same said of a file the record cannot give to either (R-3398, 2026-12-30). Each
release names every file of the recording in `Pair.matched`, so a file whose first one is gone read as an addition of the
release taken off, at every sync. The match itself says which release it is read as now, and nobody added anything where
that release was on the account at the last whole sync, each membership of the file stood then, and the file its link names was in the
playlist neither then nor now (`pair_plan._left_of_two`). It is then left as above, whether or not the other release is
listed, but not where a release of the recording came onto the account since: that is a swap, and the first build, which
left the file, kept it from being relinked and brought a second file in. The other release's rows are not hidden from it: that was tried at R-3386 and undid removals.

Which file a track is READ AS and which file stands at its PLACE are two questions (R-3407, 2026-12-30). Another file of the
recording added later brings the track back, and the match gives it to the first of its files in the playlist, the one left, so
the order moved that one to where the track is on the account. The last whole sync answers the second question: the file at the
track's place is the first with the same tracks before it as the track had on the account (`pair_plan._stands_at`). The merge
orders the two under each other's key, and the order the write leaves is compared by the same keys (`pair_write._stand_as`), or the
snapshot would say the sides differ. The first build asked more: that no file had come back since, that nothing was unread, that the
file was not already first. Each such condition put the move off to the first sync that broke it, later than with no cure at all, so
all went. It asks only for a pair whose Tidal order is written, since elsewhere the snapshot is taken with the sides apart and an
order made by hand held for one sync alone. Changing what the match reads as the track was not tried, since the files each side keeps
follow from it. The order alone still says which file a later removal takes, the first in the playlist.

## And an addition is asked of the track, never of the row that carries it (R-3354, 2026-12-30)

A row put in again was read as a person's addition by its new membership, and only of a content row the snapshot held.
Another row of the recording is read as the same track, which the snapshot held on both sides, so it was no addition at all
and the track off the account took it out, leaving neither side with it. The question is the track's: is any membership it
has now one the snapshot held, or a sync's own? If none, a person put it there (`pair_plan._another_put_in`). A sync that
skipped a side or stopped has moved no snapshot, and may have seen the row beside its track: the first build asked the order
such a sync kept, which the next one replaces and a pair whose account order is never written has none of, and a track taken
off came back by both ways. The rows the pair's record names (`Pair.matched`) only grow until the snapshot moves, so they
are asked, a row put in after its track went left out of them, and only of a track that record names, since a pair an older
version recorded names none. A sync that writes nothing leaves nothing to ask, so what it saw is not known, but for one
thing (R-3382, 2026-12-30): where it read both sides whole, they stand as the snapshot, so it begins the rows of each track
the record names none of (`pair_write.keep_rows_read`), as a snapshot taken then would. Without that a pair an older version
recorded never left that state while nothing changed in it.

## And a copy no sync has seen is an addition though another still stands (R-3383, 2026-12-30)

That question misses a second copy of a row still standing, whose first membership is the snapshot's. So each row is asked too
whether a copy of it stands that no sync has seen, beside one that a sync has (`pair_plan._copies_added`): a track held twice
that lost one has none. Ask which copy, never how many: the first build counted them, and one lost hid another added, so a
track a person put in left both sides with no sync skipped. What a sync that skipped a side or
stopped saw is again on no snapshot, and `Pair.matched` names rows and not memberships, so the record keeps the memberships such
a sync read beside their tracks (`Pair.stood`), empty at each snapshot. The row is then asked for by the key this plan reads it
under (`content_of`): one put in for another is its track there, while the link still names the first. A record without that list, from an older version,
says nothing of what was seen, and is not read as an empty one until a sync of both sides has read them as the snapshot has them.

Those memberships also tell a row such a sync saw from the same row taken out and put in again since (R-3386): it is seen only
while a membership kept of it stands. And what a sync reads beside a track is evidence only while the track is there: one that
finds the track taken off, and another file beside the row it takes out, had kept that file as seen with it, so the next sync
took it out too (R-3387). A track a person is known to have taken off has no row named for it. Another release of the
recording, listed still, keeps naming them, and their memberships are kept as ever: hiding either brought a track taken off
back in three forms, each found by random histories against the base or by reading names and memberships side by side.
**A row the record names and whose membership it does not keep reads as put in since, so no membership is hidden while a name may stand.**

A sync that cannot say who took the track off is no witness either (R-3395): over a list short of the account's count, or
with no answer on whether the service offers the track, it names no row beside one the list has not, but for the linked row
(`pair_write._perhaps_put_in_since`). That exception is what a removal is read by: with 9 alone named, and the linked row put in
beside it left out, a track withdrawn and offered again read as a person's removal, and neither side kept it. The cost
is the limit a removal with no moment always has: a track taken off just after the row went in, or one that list left out while it
was there, comes back once.

Nor does it keep the new membership of a row the record already names, put in again since any sync saw it (R-3406,
`pair_write._put_in_again_perhaps`): kept, that one stood for the membership seen before the track went, and both sides lost the
track. This is the one place a membership is hidden while a name stands, since the row is to read as put in since. So
only with every membership a sync saw of it gone, and only of a row read as one track, by the record and by that sync.

So a membership kept says too whether its track was there when it was first seen (`Pair.stood_off`, R-3397, R-3393): kept as
ever, and read as put in since. Only where every track its row is read as, now or by the record, is one a person is known to
have taken off, so another release, listed or withdrawn, leaves it as it was, and a sync that finds one listed takes that back.

## And a track the snapshot's own sync added is dated by the answer to that add, read on one clock (R-3355, 2026-12-29)

A whole sync records the dates its list gave, so a track it added is in the snapshot with none, and until the next whole
sync a person's put back of it had nothing to be later than. The account's answer to the add does say (R-3059), so the
snapshot keeps that beside when this machine asked (`Pair.own_dated`), apart from the dates a list gave.

Both are needed. The date alone tells a put back from the add, on the account's clock. But the merge weighs a put back
against the snapshot's own time and a removal in rekordbox, and both are by this machine's clock: with the account's an hour
ahead, a row a person took out minutes after the put back would come back. So the put back is counted from when this machine
asked, by how much later the account dates it than its own answer. Asked and never answered, and with the minute R-3059
holds over the answer, it is never said later than it was, so what cannot be told falls to what was done before.

The first tracks on an empty playlist had no date before them to be later than, so none was said (R-3379). A date there is
of a track put on since only if the reading is from since: served from before a person emptied the playlist, it gives a date
and a count that fit the add. So that reading is held to when the playlist last changed (`lastUpdated`), later than it said
when it was opened empty. A sitting saw that stamp move on a swap and on an add (A228).
