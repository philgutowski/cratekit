---
title: A sync pair whose only add request landed and raised loses the order a person gave its rekordbox playlist
found: round one's review of R-2996, #1812, 2026-12-23.
issue: yes
---

**The mechanism.** Where the first request of a write raises, `_write_account` keeps nothing,
so the order it owed is not recorded as begun either. The add may have landed all the same,
and the next new sync then reads its track as placed last on the account.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-2996. Three tracks
put in the order 1, 3, 2 in rekordbox, 3 newly added; the add landed and raised. The next
sync put the rekordbox playlist back to 1, 2, 3. A continue of the stopped run keeps the
order. No track is lost.

**Closes when:** an order owed beside an add whose request failed is recorded as begun with
no move sent, as one beside an add not known is, driven through `sync pair`. An issue: the
order a person made in rekordbox is undone.
