---
title: A named mirror run does not count a folder the library refuses as one it left out.
found: at both reviews of #2031, U1246, 2026-12-29.
issue: no
---

**The mechanism.** `mirror_scope.narrowed` keeps the folders left out that could be read. One the library refuses, such as two folders of one name, is in neither list, so with every other genre folder named nothing is held for it, nothing is remembered, and a track moved into it is not said to have moved.

**Measured cost.** Driven at the reviews: the track is taken off its old playlist, as a mirror naming no folder does, and the step does not say where it went; and an edit on the refused folder is decided by the next full run by its dates. A run naming no folder writes past a refused folder the same way.

**Closes when:** a refused folder is counted as one not read, by a run over named folders and by a whole one. Ledger only.
