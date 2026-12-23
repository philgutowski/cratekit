---
title: An old account list is still planned from where the read asked past its first track is as old, where a track is withheld since beside a swapped first one, or more than six hours after the pair's last sync
found: while building R-2964, #1781, 2026-12-23.
issue: no
---

**The mechanism.** R-2964 holds a pair for six hours after its sync where the
listing is what that sync left but for its first track. What still
passes: where more than the first track differs, `listing.start_is_stale` asks one
read from offset 1 or later, and one as old as the read from the start agrees with
it. Where a track that sync left is withheld since, the old list is one short, so it
is not that sync's list but for its first track. A track the account lists twice is
recorded once, so an opening track listed again further on is not looked for there,
and a repeat before a change past the first page is taken for the change. And past `LATELY` nothing is asked or held; the longest
old read measured was two hours. No version tag is compared, since A297 (#1748)
closed at Sitting 136 with none recorded.

**Measured cost.** Driven at the review on the stand in: with a track withheld since,
the old first track came back into rekordbox beside the new one, and the next sync
put it back on the account. With the opening track, or a track before the change,
listed twice, the next sync undid the last one on the rekordbox side and the account
kept it. The other two were not driven and would do the same. The gate shows each change.
None was seen live.

**What the hold costs instead.** Driven: a person's own swap of the first track
on the account within six hours of a sync waits until they are over, and so does
a first track the service relinked, and a pair of one track whose own write to the
account landed and could not be read back, so was not recorded. Sitting 136 saw one
track asked for under one id and served under another, though not whether it was a
first one. The message says when the wait ends.

**Closes when:** a sitting's readings show whether an old read carries another version
tag than the playlist's current one. If it does, comparing the tags tells both,
and lets a person's own swap of the first track sync at once. Ledger only until
then: nothing in the container can settle it.
