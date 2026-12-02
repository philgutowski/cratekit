---
title: A removed track's My Tag links are deleted under their own admission, beside the removal set rather than in it
found: at the build of #1321, U1051, 2026-12-02.
issue: no
---

**The mechanism.** The brief asked that `djmdSongMyTag` join
`COLLECTION_REMOVAL_TABLES`. `tests/test_rb_writer_guard.py` pins
`DELETABLE_TABLES` to A185's seven tables and refuses `deletions` naming the
link table, and a cloud session may not edit that file. So the link table is
`REMOVAL_LINK_TABLES` in `src/cratekit/core/rb_tables.py`, admitted by its own
`unlinks` argument to `guard_violations`, which admits a hard delete there and
no soft delete marker, and `REMOVAL_REACH` is the union every reader of "what
a removal deletes" now asks. The behaviour is the brief's; the shape is two
sets where it named one.

**Measured cost.** None to a person. A maintainer reads two sets where one
would do, and a later table measured to leave with its track has to choose
which it joins: one whose marked rows go too belongs in the removal set, one
whose marked rows stay belongs beside it.

**Closes when:** a session that may edit the guard suite decides whether to
fold the link table into `COLLECTION_REMOVAL_TABLES` with its marked row filter,
or keeps the two admissions and says why in the pin's docstring. Ledger only.
