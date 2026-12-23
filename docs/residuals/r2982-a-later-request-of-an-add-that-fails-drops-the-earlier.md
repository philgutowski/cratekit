---
title: An add of more than a hundred tracks whose later request fails keeps nothing of what the earlier ones landed, so a sync pair can take a right track off both sides
found: at the build of R-2982, #1802, 2026-12-23.
issue: yes
---

**The mechanism.** `TidalAccount.add_tracks` sends `ADD_CHUNK` tracks a request. A request
that raises after an earlier one was answered ends the call with nothing in `unconfirmed`,
so `adds.add` cannot tell it from an add that never began: it raises and keeps nothing.
R-2982 keeps what the answers named only where the read back after the last request is
what failed. The callers that ask a hundred at a time send one request each and do not meet
it; `sync pair` hands over its whole add.

**Measured cost.** Driven on fakes. Through `adds.add`, 150 asked: the first request landed
100, the second lost its connection, and nothing was kept. Through `sync pair`, one track
off and two on at one track a request: the first landed, the second failed, and the pair
kept no record of what its write left. A sync over a list from before that write, as long as
its count, then took a right track off the account, and the sync after took its row out of
the rekordbox playlist. With the shipped request size it takes a pair adding over a hundred
tracks, a failure part way and a stale list together.

**Closes when:** a request that fails after another was answered leaves what the answers
named landed and the rest unconfirmed, as a failed read back does, driven through
`sync pair`. An issue: tracks can leave both sides.
