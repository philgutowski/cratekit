---
title: A track new since the last whole sync, put on Tidal by a sync with rekordbox skipped and taken off on Tidal since, is put back there
found: at the build of R-3057, #1872, 2026-12-24.
issue: yes
---

**The mechanism.** The snapshot never held the track, so the next plan finds it in rekordbox alone and reads it as added
there. Since R-3057 the pair keeps that Tidal answered that sync's add (`Pair.asked`, `pair_stopped.LANDED`), and that is not
asked of a track the list does not show. R-3057 is the other way round, a removal made in rekordbox.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3057. 6 added in rekordbox, a sync with rekordbox skipped, 6
taken off on Tidal: the next sync adds it on Tidal again and keeps it in rekordbox, the gate listing an addition.
Taken off there once more, it stays off both sides.

**Closes when:** a track that sync's add is known to have put on Tidal, gone from a list known to be from after it and its
row still in rekordbox, is read as taken off. Earns an issue by the board bar's (c): a removal has to be made twice.
