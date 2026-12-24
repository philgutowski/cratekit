---
title: A track Tidal adds without naming, its list read back as old as its count and no request having raised, is still read as refused and its sync pair recorded without it
found: at the build of R-3029, #1843, 2026-12-24.
issue: no
---

**The mechanism.** `_added_read_back` knows a list from before the add by its count, by a track the
answers named, or by one just taken off. Where the add asked for one track, no answer named it, and
the list and its count are both from before the add, none of these speaks, and a track Tidal really
refused gives the same answer, count and list. R-3029 holds a track only where an earlier add, or an
earlier sending of the same request, may have landed it. R-2997 names the same reader for another cause, a read that fails.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3029: 1, 3, 2 in
rekordbox, 3 newly added, added by Tidal and not named. That sync said the pair synced without 3 and
sent no order; the next, served right, put rekordbox back to 1, 2, 3. No track is lost. Whether
Tidal serves an old count beside an old list there is not measured.

**Closes when:** something tells the two apart, a second reading after a wait for one. Ledger only:
#1843 asks that a refused track with no earlier stop is read as refused, as before.
