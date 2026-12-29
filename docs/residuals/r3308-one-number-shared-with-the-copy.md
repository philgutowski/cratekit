---
title: A database copy put back by hand is not told where every number it shares with the last sync is on no row
found: at the build of #2068, R-3308, 2026-12-29.
issue: no
---

**The mechanism.** A copy that has counted past the last sync is told by a row stamped with a number that sync had read past. Where the copy holds no such row there is nothing to read. In the fuzz the last sync had counted one change past the copy, and the one row the copy gave that number to had changed again since. Numbers the copy spent on taking rows out are on no row either, and one that went to a change of more than 64 rows at the last sync names none, so any row may hold it.

**Measured cost.** Driven on fixtures: 3 of 180 random histories with an older copy put back and counted past, each with one number between the two. The cost is R-3308's: the track added since the copy is planned off the Tidal playlist, shown at `sync.pair.account` first. `docs/GUIDE.md` says when a copy cannot be told, and to restore with `crate restore run`, which lets go by itself.

**Closes when:** a sign is found that a database's own history leaves with no row to carry it. Ledger only: it needs a copy put back outside every verb, with almost nothing changed since it was made.
