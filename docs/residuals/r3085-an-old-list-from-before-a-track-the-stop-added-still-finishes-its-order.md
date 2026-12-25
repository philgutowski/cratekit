---
title: A sync pair after a stop that also added a track to Tidal, served an old list from before that add in the order the stop was moving Tidal to, still records it as synced, and the half done order goes into rekordbox
found: at the build of R-3085, #1906, 2026-12-25.
issue: yes
---

**The mechanism.** R-3085 waits for a second reading where Tidal is known to have stood in the whole order a stop's moves end in before that stop. Where that order holds a track new with it, Tidal never stood in the whole of it, so a list in the rest of that order, the new track not in it, is still taken for the landing with that track not listed yet (`pair_plan._pending`, `pair_stopped.shows`). A list from before the stop, in an order Tidal then stood in, reads the same.

R-3087 is about the same place holding a pair too long, and this about it not holding one.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3085 and after: a pair synced as 4, 3, 2, 1, then as 1, 2, 3, 4; rekordbox put to 5, 4, 3, 2, 1 with 5 new, the sync stopped at its first move, which landed; the next sync served 4, 3, 2, 1 at every offset; the later ones leave both sides in the half done order, 2, 1, 3, 4, 5, and say them synced. No track is lost.

**Closes when:** a list lacking a track the stop added, in an order Tidal is known to have stood in without that track, waits as R-3085's does within the six hours, driven through `sync pair`, with an order whose track Tidal is not listing yet still finished as `tests/test_sync_pair_hidden_stop.py` holds it. An issue: an order a person made is undone and the pair said synced.
