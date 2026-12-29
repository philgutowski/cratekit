---
title: Where a track a stopped sync pair added is taken out of rekordbox and put back alone, an old list without it is still taken for the landing
found: at the build and the review of R-3143, #1969, 2026-12-27.
issue: no
---

**The mechanism.** R-3143 has a list lacking a track added since wait for a second reading, but where each track it lacks has a row put in rekordbox anew since the stop and the stop was moving no other track past another (`pair_stopped.may_be_from_before`, its `put_anew`). Taken off both sides and put back in rekordbox, which `tests/test_sync_pair_hidden_stop.py` holds, the list is the true one and the sync writes at once. Taken off rekordbox alone, Tidal still holds the track where the stop left it, and an old list looks the same.

**Measured cost.** The same before R-3143 and after. Synced as 1, 2, 3, 4; rekordbox put to 1, 2, 5, 3, 4 with 5 new, the sync stopped at its first move, Tidal at 5, 1, 2, 3, 4; 5 taken out of rekordbox and put back at its place. With a list old at every read and the writes reaching Tidal, driven in six shapes, rekordbox kept 1, 2, 5, 3, 4 in each. With a fake that drops what is written over the old list, both sides end 5, 1, 2, 3, 4. Whether Tidal ever does that was not measured. Old from its start alone it ends right.

**Closes when:** the list is told from one read after the track came off Tidal, with the tests above unchanged. Ledger only: it takes a stop, the row replaced by hand and an old list at every offset, and no provider was shown to end it wrong.
