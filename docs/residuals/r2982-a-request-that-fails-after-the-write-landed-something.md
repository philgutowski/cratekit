---
title: An account write whose add request fails after a removal or an earlier request landed keeps nothing of it, so a sync pair can take a right track off both sides
found: at the build of R-2982, #1802, 2026-12-23, and widened by its review.
issue: yes
---

**The mechanism.** `_write_account` keeps what a write left only when some track of the add
is `unconfirmed`. A request that itself raises leaves none, so the pair keeps nothing: not a
removal that landed just before it, and not what an earlier request of the same add landed,
a request carrying `ADD_CHUNK` tracks. R-2982 covers only the read back that fails after
the last request. The callers other than `sync pair` ask for one request's worth at a time.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-2982. One track off
and one on at the shipped request size: the removal landed, the add request landed and
raised, and the pair kept no record. The provider then served the list from before the
write, as long as its count: a fresh sync and a continue each took a right track off the
account, and the sync after took its row out of the rekordbox playlist. The same with an
add of several requests whose second failed. Through `adds.add`, 150 asked: 100 landed and
none were kept. The old list as long as its count was set on the fake; R-2942 and R-2979
say that state was not seen live.

**Closes when:** whatever a pair's write is known to have landed before any request of it
raised, removals included, is left on the pair, driven through `sync pair`. An issue:
tracks can leave both sides.
