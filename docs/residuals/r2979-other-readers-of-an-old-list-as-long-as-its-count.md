---
title: label heard, label playlists, export set and the other readers of an account playlist still take an old list as long as its count as whole, so label heard can remove a dated playlist holding a track it never saw
found: while building R-2979, #1801, 2026-12-23.
issue: yes
---

**The mechanism.** `src/cratekit/modules/outbound/whole.py` refuses a playlist served stale, and for
every reader but the two prunes that is judged only where the list is short of its count. After a
change that adds as many tracks as it takes off, the old list is as long as the new count. R-2979 asks
once more where a prune would call a track off, and in the adapter's removal; `label heard`, the year
and dated playlists of `label playlists`, `export set`, a collection export, the set builder and
`organize`'s debris step ask nothing.

**Measured cost.** Driven through both acts of `label heard` on the adapter over a stand in for the
provider: a dated playlist of four with one track taken off and one put on by hand, the old four
served. The plan said every release on it was heard, and the approval removed the playlist with the
track put on by hand still on it. The others were read in the code: `export set` says a person took
off a track that is there, and an add can be sent again, which the client skips. The provider serving
this state was set on the stand in, never seen live.

**Closes when:** `label heard` asks from past the start before it removes a dated playlist, and each
reader that says a track was taken off does the same before it says so (`playlist_listing`'s
`leaving`). It earns an issue because a playlist leaves the account with a track nobody was shown.
