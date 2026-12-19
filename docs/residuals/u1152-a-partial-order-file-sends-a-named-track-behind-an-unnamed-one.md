---
title: A partial playing order file sends a named track to the named places, behind a track it does not name
found: at review round one of #1609, U1152, 2026-12-19.
issue: no
---

**The mechanism.** `playlist_add.placement` keeps every track the order file
does not name at its place and fills the places the named tracks hold with the
named tracks in the file's order. So a playlist holding 1, 2, 3, with row 4
added and an order file of 1, 4, 2 (track 3 left out), reads 1, 4, 3, 2: track
2 leaves place 2 for the last named place, behind the unnamed track 3. The
rule is the brief's ("rows FILE2 does not name keep their relative order") and
the gate's `moved` list shows the move before anything is written.

**Measured cost.** Driven by the review on a fixture: a set read in an order
the DJ may not have meant, only when the order file leaves out a track the
playlist holds, shown on the gate first. A full set list, the producer the
card names, is unaffected. No false report.

**Closes when:** Phillip says which a partial order file should mean, the
named places as now, or each unnamed track carried behind the named track it
followed; ledger only, since the gate shows the outcome before the write.
