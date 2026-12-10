---
title: A rollback the guarded commit does not make still empties the binding's buffer, so a second handle rolled back mid write blinds the write handle's whitelist
found: at the review of #1455, U1098, 2026-12-10.
issue: no
---

**The mechanism.** The binding's `rollback` empties its process wide update buffer. U1098 keeps another live handle's entries across `open_db`, `close_db`, the two copy opens and `commit_guarded`'s own commit and rollback (`registry_buffer_kept`), but about fifteen other `db.rollback()` calls in `src` (`rb_adds_only`, `rb_removal`, `trees.rollback_quietly` and the writers) still empty it. A second handle rolled back through one of them after the write handle flushed a change leaves that change in neither source the whitelist reads.

**Measured cost.** Not reached through a verb. The review drove the shape with two handles in a scratch test, and spied on the buffer's clears across about 25 write path suites (twins, favourites, intake land and its rehearsal, owned hearts, swipe apply, adopt apply, label sync, organize, restore, cutover, analyze adopt, playlist redate, sync pair): no rollback emptied a buffer holding another live session's entries. The adds only backstop and the SQL read backs still stand behind it.

**Closes when:** every rollback in `src` goes through one writer helper that keeps another handle's entries, or the binding's buffer is read per handle. Ledger only: no verb reaches it.
