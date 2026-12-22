---
title: An --only pass still lists and lands what earlier taken playlists owe
found: at the review of #1660, U1167, 2026-12-22.
issue: no
---

**The mechanism.** `crate sync land --only` filters the account playlists
`sync all` queues and nothing after it, so its `intake missing --run` listing
joins, as every pass's does (U1113, R-2577), the tracks earlier taken
playlists still owe and the leftovers log's answered questions. Asked to land
just the named playlists, the pass also downloads and lands those tracks,
into their own playlists' INBOX playlists. The review drove it: a held back
earlier playlist owing one track had that track listed beside the named
playlist's.

**Measured cost.** No wrong write: a full pass lands the same tracks, and
they finish an earlier playlist's mark. A person who expected only the named
playlists sees a few more tracks land; the guide and the crate-sync skill now
say so.

**Closes when:** Phillip chooses between keeping it (the recommended reading,
the one seam the card asks for) and an `intake missing --run` flag that leaves
the owed rows out of a filtered pass, a second seam. Ledger only.
