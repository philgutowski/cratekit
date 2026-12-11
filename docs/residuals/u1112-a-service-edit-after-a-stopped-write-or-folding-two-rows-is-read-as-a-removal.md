---
title: A track the service swaps or withdraws is still taken out of a paired twin when a stopped write added it, or when the service folds two twin rows of one recording into one release
found: at the review of #1490, U1112, 2026-12-11, round one.
issue: yes
---

**The mechanism.** `sync/pair_plan._service_edits` reads what left the account
against the pair's recorded base, `held.account`. After a write that stopped
part way through its order and committed rekordbox, the merge reads a folded
base built from the stopped write's start instead, so a track that write added
is not in the base the service edits are read against, and a withdrawal of it
reaches the merge as a removal with no catalogue call. Separately, when two
twin rows of one recording (linked to two releases) are both replaced by one
new release, the first row is relinked and the second release, still offered,
reads as a person's removal.

**Measured cost.** Driven by the review on the disposable database: the stopped
order harness of `tests/test_sync_pair_stopped_order.py` stopped a write after
two moves, the service withdrew the track that write added, and the next sync
removed its row with no offer asked; rows 2 and 7 sharing an ISRC, linked to
two releases, both replaced by one, removed row 7. Neither is a regression:
the base removes both. Whether the live provider produces either is unmeasured.

**Closes when:** the service edits are read against the base the merge reads
(the folded base included), and a release that replaced several gone releases
of one recording relinks every row it stands for.
