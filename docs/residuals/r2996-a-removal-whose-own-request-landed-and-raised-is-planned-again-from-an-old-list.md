---
title: A sync pair's removal whose own request landed and raised keeps nothing, so a list from before it takes a right track off both sides
found: at the build of R-2996, #1812, 2026-12-23.
issue: yes
---

**The mechanism.** `remove_tracks` is never retried, and where its first request raises
nothing is known to have come off, so `_write_account` keeps nothing on the pair, as
R-2996's card asked. That request may have landed. Its pair's last known list is then the
one from before the write, so a list served from before it is taken as right, and the
removal is planned again by position. A continue asks for the same removal the same way. The
same holds for the tracks of a later removal request that failed, on a continue.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-2996. One track off
and one on: the removal landed and raised a lost connection, leaving t2. The provider then
served t1 and t2 under a count of two. A fresh sync and a continue each took t2 off the
account, and the sync after took row 2 out of the rekordbox playlist. The old list as long as
its count was set on the fake; R-2942 and R-2979 say that state was not seen live.

**Closes when:** a removal whose request failed is recorded as asked and not known, and a
later sync or continue holds a list still showing its tracks to a second read before it asks
again, driven through `sync pair`. An issue: a right track can leave both sides.
