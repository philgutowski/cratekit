---
title: A track new since the last whole sync, put on Tidal by a sync with rekordbox skipped and taken off in rekordbox since, comes back on both sides
found: at the build of R-3046, #1859, 2026-12-24.
issue: yes
---

**The mechanism.** The snapshot never held the track, so no date of it decides anything (R-3046). With
rekordbox skipped no snapshot is recorded, and the next plan reads a track Tidal lists, neither base holds
and rekordbox lacks as one added on Tidal since. An add that raised, or was left not known, is
told by the row it asked for (R-3026); one that was answered keeps no such row. The gate lists it as
an addition to rekordbox and names no conflict, so it does not say who added it.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3046. 6 added in rekordbox, a sync with
rekordbox skipped, 6 taken off in rekordbox, its row flagged or gone: the next sync puts it back there and
leaves it on Tidal. Taken off once more after that, it stays off. Where that sync's add landed and
raised it stays off at once if Tidal dates it no later than that write, and comes back if later.

**Closes when:** a sync that records no snapshot keeps the row of each track its own answered add put on Tidal,
as R-3026 keeps one not known to have landed, or the sides it left agreeing move that track's base as
R-3025 moves one over a stop. Earns an issue by the board bar's (c): a removal has to be made twice.
