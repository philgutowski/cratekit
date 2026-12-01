---
title: A hand No vocals answer cannot take the vox My Tag off a track that already carries it
found: at the build of #1163, U999, 2026-12-01.
issue: yes
---

**The mechanism.** Decision 8 of idea #1148 says a hand answer outranks the model and the `vox` My Tag follows it. A No vocals answer on a row that already carries `vox`, `male vox` or `female vox` would have to remove a `djmdSongMyTag` association. The guarded writer admits no delete and no soft delete in that table (`rb_tables.REMOVABLE_TABLES` and `DELETABLE_TABLES`), and `tests/test_rb_writer_guard.py`, which no unit may edit, pins both sets and names `djmdSongMyTag` among the tables a delete is refused in even when asked for. So `swipe apply` shows such an answer as `left`, `the guarded writer removes no My Tag, so the vocal tags it carries stay`, and leaves it waiting; `metadata mytags-vocals` reads it first and never adds the tag back, but the tag already there stays, and the routing verbs that read it keep the track under `with vox`.

**Measured cost.** Driven in `tests/test_swipe_vocals.py`: a No on a row tagged `vox` and `male vox` writes nothing, the database byte identical, the answer waiting. A DJ's No vocals on a track the model called vocal does not move it out of `with vox` until the tag is taken off by hand in rekordbox. A workflow the card promised cannot finish, board bar (c).

**Closes when:** Phillip answers the question on #1163 and a card builds the chosen way: a guard widened by exactly the My Tag link table for this one removal, rehearsed and checked at an attended sitting; or an additive `no vox` value routing reads over `vox`; or the limit is accepted and documented. The waiting answers are applied by that card.
