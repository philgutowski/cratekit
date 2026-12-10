---
title: counter_at_commit counts another live handle's buffer entries, which commit_guarded now sets aside, so a removal's read back would report a stamp above the counter
found: at the review of #1455, U1098, round two, 2026-12-10.
issue: no
---

**The mechanism.** `rb_removal.counter_at_commit` predicts the local update count as the count now plus the length of the binding's whole buffer. Since U1098, `commit_guarded` commits inside `registry_buffer_kept(closing=db.session)`, which sets another live handle's entries aside, so the binding's autoincrement no longer counts them. `rb_positions._stamp`, reached through `close_gaps`, reads the same count. A held entry from another handle therefore makes the prediction one or more above what the commit counts. The docstring's "the count now plus the buffer's length" no longer describes what the commit does.

**Measured cost.** Driven with a second handle on a copy holding a flushed `ColorID` while `CollectionRemoval.prepare(...).commit()` ran on the live handle: `read_back()` said "localUpdateCount reads 280 after the commit, and the renumbered rows were stamped 281", so a removal that landed is told as one that did not verify. That shape was not reached through a verb: the review spied on `commit_guarded` and `counter_at_commit` across 24 write path suites, 1056 calls, and none had another live session's entry in the buffer.

**Closes when:** `counter_at_commit` counts only the entries no other live session holds (`_held_by_another(entry, db.session)` false), as the commit does, with a test of a second handle's held entry beside a removal. Ledger only: left at the two fix round cap, since no verb reaches it.
