---
title: The date a sync holds its own add to is the playlist's, and how it stands to the date Tidal gives the track was never seen on a live account
found: at the build of R-3059, #1873, 2026-12-24.
issue: no
---

**The mechanism.** `last_item_added_at`, which the client reads inside its add, says when a playlist's last track was
added. The plan compares it with the date Tidal lists for the track. Nothing here shows the two are the same moment, so
`OWN_ADD_OVER` holds a minute over it, a choice and not a measured fit.

**Measured cost.** None seen, since no live account was asked. On fakes, a track dated more than a minute after its playlist, taken off
in rekordbox alone, would come back on both sides, which R-3046 ended. Dated within it, it stays off, driven at 30
seconds. A person's put back inside the same minute is taken off: with Tidal's clock more than about nine minutes ahead
that is new, since it is dated past the ten minutes that stood before (4 of 4 at 700 and 3600 seconds ahead).

**A second way in, by old readings.** Where the plan's listing, the adapter's own and the opened playlist all lack a person's add
from more than a minute before, and the reading inside the sync's add is from between the two, the date is the person's and the count
beside it agrees. The sync's own add, off in rekordbox alone since, then comes back where Tidal's clock runs ahead, driven at
300 seconds; clocks level it stays off. The readings were made by a fake; no provider was seen serving them.

**Closes when:** an attended sitting reads both dates of one add, and the minute is cut to what it shows. Ledger only.
