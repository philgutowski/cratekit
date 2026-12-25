---
title: A track new since the last whole sync, put first or second on Tidal by a sync with rekordbox skipped and taken off on Tidal since, is still put back there for six hours
found: at the build of R-3067, #1881, 2026-12-25.
issue: no
---

**The mechanism.** A list read again past its first track says nothing of that place (R-2964). Where no track that sync
left ahead of this one is listed past the first place, the list from before the add and a right one can look alike to that
read, so `pair_held.known_gone` answers no and the plan reads the track as added in rekordbox, as before. So also where
one track or none is left on Tidal, whatever the hours since, since a person may have put the track back alone and be
served the list from between (`sync pair` took its row out over one, found in the second review round), and where the list shows a track the last write did not leave and Tidal does not date since
(another release Tidal swapped in, a stopped sync undone by hand), and while a stopped order stands on the pair.

**Measured cost.** Driven on fakes through `sync pair`. 6 put first by that sync and taken off on Tidal: the next sync
puts it back there and keeps its row. Taken off once more, it stays off both sides. Six hours after the pair's last sync
it is read as taken off, except beside a stopped order or with one track or none left there, where taking it off once
more holds.

**Closes when:** a read of the first place that no old list answers is found. Ledger only: nothing is lost, the other way
would take a row out of rekordbox for a track Tidal holds, and it ends by itself or on a second removal.
