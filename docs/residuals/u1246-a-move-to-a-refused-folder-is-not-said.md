---
title: A named mirror run does not say that a track moved to a folder the library refuses.
found: at the review of #2031, U1246, 2026-12-29.
issue: no
---

**The mechanism.** `mirror_scope._moves` reads where a track went from the folders left out that could be read. One the library refuses, such as two folders of one name, has no rows to read, so a track moved into it reads as in no genre.

**Measured cost.** Driven at the review: the track is taken off its old playlist, as a mirror naming no folder does, and the step does not say where it went.

**Closes when:** a refused folder is counted as one not read. Ledger only: the same track is taken off by a whole run.
