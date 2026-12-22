---
title: The rule crate tag measure scores beside the model has no playlist votes, where a sync pass gives tag guess some
found: at the review of #1736, U1203, 2026-12-22.
issue: no
---

**The mechanism.** `tag guess` weighs an artist's other tracks and, in a sync pass,
the genres of the playlists a track came in with. A landed track keeps no record
of those playlists, so `measure.Rule` gives the planner the artist's tracks alone.

**Measured cost.** On one made up playlist of five tracks of one genre the planner
answers and the measured rule does not, so the rule's share right is a floor.
The report and the guide both say so.

**Closes when:** the attended measurement is read with it in mind, or a pass keeps
which playlists each track came in with. Ledger only.
