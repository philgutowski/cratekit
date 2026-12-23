---
title: A sync pair write that skipped rekordbox and stopped at its order hides an earlier stopped one that wrote it, so a track taken off since comes back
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
back on both. The same where the second write came to its order and stopped before a move.
A second stop at an add that raised or is not known whole no longer does this (R-3020).

**Closes when:** the bases are folded from the latest stopped write that wrote rekordbox while
the moves are read from the one that sent them, driven through `sync pair` with the held
listing's own check (`pair_held.Left`, which R-3021 names for another cause), which reads
that same write. An issue: a removal
a person made is undone and the pair said synced.
