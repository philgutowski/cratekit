---
title: An add a stopped sync pair never read back, taken off both sides since and put back on Tidal, is taken off Tidal again
found: at the build of R-3045, #1858, 2026-12-24.
issue: no
---

**The mechanism.** R-3045 holds a stopped write's own add to the date Tidal gave it in the list
that write read back after it. Where Tidal's answer named the add and the connection was lost as the
order began, before any such read, there is no such date, so over one stop the track
reads as taken off in rekordbox alone, and over a second stop its date is held to that stop's time
(R-3025). The same holds where Tidal gave the add no date there, where that list may be from before
it, and for a track a later sync asked for that it did not read back either. An add whose request
raised is told by R-3026's rule instead.

**Measured cost.** Driven on fakes through `sync pair`: the next sync takes the track off Tidal, and
added once more after that it stays. Over two stops, one taken off in rekordbox alone comes back
where Tidal's clock runs ahead by more than the seconds between the add and that stop.

**The same gap, by an older list.** The write tells a list from before its add by the latest date
known there before it. A first date no record held, of an add answered and never read back or of a
person's add no sync listed, is not known: with the track off both sides and added again, a list
older than that, served to the order's reading, gives the first date, which is then kept. Taken off
in rekordbox alone after that, the track comes back where Tidal's clock runs ahead. The older list
was injected; no provider was driven serving one after a newer. The same where a continue added the
track again and was lost before its reading, since the order it began dropped the date it
had forgotten, and where a sync that recorded nothing had asked for it since the snapshot, since the
date the snapshot held of it was moved on then (R-3046).

**A continue that asks again.** Where one of a stop's adds was taken off Tidal, its continue asks for
all of them again and forgets the date read of each, so another of them, never off, is as one never
read back until a later reading of that run's dates it.

**Closes when:** a write reads the playlist back after an add it could not otherwise date, which costs
a request on a connection that has just failed. Ledger only: the card for R-3045 ruled that no
request is added for this.
