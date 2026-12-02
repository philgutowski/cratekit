---
title: The source guards on who passes deletions or unlinks read module and callee, so a second caller inside the writer passes unseen
found: at the review of #1321, U1051, 2026-12-02.
issue: no
---

**The mechanism.** `test_only_the_collection_removal_asks_a_commit_to_admit_a_delete`
in `tests/test_sync_removed.py` and U1051's
`test_only_the_collection_removal_asks_a_commit_to_admit_an_unlinking` in
`tests/test_removal_mytag.py` compare the set of `module::callee` pairs that
pass the keyword. `CollectionRemoval.commit` passes it to `commit_guarded` in
`core/rb_writer.py`, so any second function in that module calling
`commit_guarded(..., unlinks=...)` or `deletions=...` adds no new pair.

**Measured cost.** Driven by the review on a copy of the tree: a second such
caller appended to `rb_writer.py` left both guards green. No such caller exists;
the SQL confinement still binds any removal that reaches the database through
`CollectionRemoval`, but a new commit path in the writer would not be named.

**Closes when:** the guards count the callers by enclosing function (or by
call site) rather than by module and callee. Ledger only: a guard that misses a
case no producer exists for, on a maintainer facing surface.
