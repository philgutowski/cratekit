---
title: A sync pair run continued over a list from before its own write, as long as its count, takes a right track off both sides, since the check never reads what the write left
found: round one's review of R-2982, #1802, 2026-12-23.
issue: yes
---

**The mechanism.** A stopped write keeps on its pair what it left on the account
(`PairStore.leave`), and a new plan holds a listing to it. The check a continue makes before
it writes, `_as_planned` and `_beyond` in `src/cratekit/sync/pair_check.py`, takes a listing
the plan itself read as the playlist not yet written, and never looks at that record.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-2982. One track off
and two on, one of the two not addable, the read back lost: the account held t2 and t3 and
the pair kept that. Continued while the provider served t1 and t2 under a count of two, the
run took t1 off by position, which was t2, and stopped saying the read back differed. The
next sync took row 2 out of the rekordbox playlist. A park on the call ceiling prints that
continue command, so a person may give it within minutes. The old list as long as its count
was set on the fake; R-2942 and R-2979 say that state was not seen live.

**Closes when:** a continue whose listing is not what the pair's own stopped write left asks
again or refuses, as a new plan does, driven through `sync pair`. An issue: a right track
can leave both sides.
