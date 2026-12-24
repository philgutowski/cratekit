---
title: After a sync pair stopped among the moves it sent, and a later sync that skipped rekordbox finished its order, a Tidal order a person made since is still undone
found: at review round one of R-3038, #1849, 2026-12-24.
issue: yes
---

**The mechanism.** A stop that sent moves is retired only by a run that recorded both sides, so a sync that skipped rekordbox and finished its order leaves the stop standing. The next plan reads the account against that stop, where an order off its path is a provider still moving and not a person's until readings agree, and its own order is finished again (`plan_pair`, `_moved_since_stop`). R-3038 ends a stopped order a later sync took over only where the stop sent no move, since a stale order must never be read as a person's (`stop_passed`).

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`. A pair synced as 1, 2, 3, 4; rekordbox put to 4, 3, 2, 1 and the sync stopped at its first move; a sync that skipped rekordbox finished it, Tidal at 4, 3, 2, 1; Tidal put to 1, 4, 2, 3, to 3, 1, 2, 4 or to 2, 1, 3, 4: the next sync left both sides 4, 3, 2, 1. No track is lost. One shape is worse than on `main`: with Tidal put to 2, 1, 4, 3, a sync skipping rekordbox, rekordbox put to 2, 3, 1, 4 and a stop at its first move, then Tidal put to 4, 1, 2, 3, the branch leaves both sides 2, 3, 1, 4, where `main` never sent that rekordbox order, so it stopped at none and keeps the Tidal one.

**Closes when:** a sync that finished a stopped order's moves and read them back ends that stop's order whichever side it skipped, driven through `sync pair`, and an old order the provider serves again is still never read as a person's. An issue: an order a person made is undone and the sync says it is done.
