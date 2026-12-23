---
title: A sync pair write that skipped rekordbox and stopped at its order, or after part of it landed, hides an earlier stopped one that wrote it, so a track taken off since comes back
found: at the build of R-3020, #1836, 2026-12-23.
issue: yes
---

**The mechanism.** A plan reads one stopped write for its moves and its bases alike. A later
write that came to its order stands, since only it says what it left there and how far its
moves got (`pair_stopped.stopped_writes`), and where its rekordbox side was skipped it folds nothing,
so what the earlier write put in rekordbox reads as a person's addition again.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3020. A first stop
brought 5 into rekordbox; a second sync, rekordbox skipped at its gate, landed its add and
stopped at its last move; 5 was then taken off, on either side, and the next sync put it
back on both. The same where the second write came to its order and stopped before a move, and where
its removal, or the first of its add requests, was known to land before the next raised. A
second stop with nothing known to have landed no longer does this (R-3020). Reading each of
these beside the first write was built and taken back at R-3020's review: the first write's
bases do not know a removal the second made, so a track put back on Tidal was taken off.

**Closes when:** the bases are folded from the latest stopped write that wrote rekordbox while
the moves, and what a write is known to have taken off or added, are read from the later one, driven through `sync pair` with the held
listing's own check (`pair_held.Left`, which R-3021 names for another cause), which reads
that same write. An issue: a removal
a person made is undone and the pair said synced.
