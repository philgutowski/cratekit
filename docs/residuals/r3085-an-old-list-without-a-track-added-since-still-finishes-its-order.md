---
title: A sync pair after a stop, served an old list from before a track was added to Tidal in the rest of the order the stop was moving it to, still records it as synced, and the half done order goes into rekordbox
found: at the build and the review of R-3085, #1906, 2026-12-25.
issue: yes
---

**The mechanism.** R-3085 waits for a second reading where Tidal is known to have stood in the whole order a stop's moves end in before that stop. Where a track of that order was added since, by the stop or by an earlier whole sync, Tidal never stood in the whole of it, so an old list in the rest of the order, that track not in it, is still taken for the landing with the track not listed yet (`pair_plan._pending`, `pair_stopped.shows`). Beside R-3087, which is about the same place holding a pair too long.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3085 and after, the old list served at every offset. A pair synced as 4, 3, 2, 1, then as 1, 2, 3, 4; rekordbox put to 5, 4, 3, 2, 1 with 5 new, the sync stopped at its first move, which landed; the next sync served 4, 3, 2, 1: both sides end 2, 1, 3, 4, 5, the half done order. With 5 synced whole before the order was put back, that sync also takes 5 out of rekordbox, and the next brings it back. No track is lost in the end. Served from the list's start alone, the second is left out and settles right.

**Closes when:** a list lacking a track added since, in an order Tidal is known to have stood in without it, waits as R-3085's does within the six hours, driven through `sync pair`, with an order whose track Tidal is not listing yet still finished as `tests/test_sync_pair_hidden_stop.py` holds it. An issue: an order a person made is undone and the pair said synced.
