---
title: "A second handle's open empties the binding's process wide buffer, so the whitelist misses a change the write handle already flushed, and a refusal's reason differs between the Mac and Linux"
date: 2026-12-10
category: integration-issues
module: "src/cratekit/core/rb_changes.py, src/cratekit/core/rb_writer.py, src/cratekit/core/rb_copies.py, src/cratekit/core/rb_versions.py, tests/test_rb_writer_db.py, tests/test_sync_twins.py"
problem_type: integration_issue
component: database
severity: high
root_cause: missing_validation
resolution_type: code_fix
applies_when:
  - "A write path opens a second database handle (a capture's integrity check, a copy's table listing, a version probe) between a write and its guarded commit"
  - "A refusal reads one reason on the Mac and another on Linux"
  - "A test commits its setup through the raw session rather than the binding"
  - "A test proves a backstop by writing a column the check before it already refuses"
symptoms:
  - "A test asserting adds-only-violated reads whitelist-violation on the Mac only (since U1104, compare the SQLAlchemy versions first)"
  - "The whitelist sees no modification for a column no policy admits, once the session autoflushed"
  - "A guarded commit refuses a soft delete a test's setup committed earlier"
related_components:
  - testing_framework
tags:
  - guarded-writer
  - registry-buffer
  - autoflush
  - whitelist
  - adds-only
  - platform-difference
---

# A second handle's open empties the binding's buffer and blinds the whitelist

## What happened

U1093 to U1095 added tests that rewrite `Commnt` on an existing row before an
adds only write and assert `adds-only-violated`. They passed on Linux and read
`whitelist-violation` on the Mac. The brief's lead was the Mac's `/var` to
`/private/var` link; a symlinked temporary folder on Linux changed nothing.

## The cause

The whitelist reads two sources: the session's `new`, `dirty` and `deleted`,
which any autoflush empties, and pyrekordbox's update buffer,
`RekordboxAgentRegistry.__update_sequence__`, a class attribute shared by
every handle in the process (W2, P7). pyrekordbox empties that buffer on
every `open`, `close`, `commit` and `rollback`, whichever handle calls it,
and `open_db` emptied it again. The twins write autoflushed the rewrite in
`recheck`, then `trees.attached_capture` ran the capture's integrity check,
which opens a handle on a copy. That open emptied the buffer, so at the
commit neither source held the rewrite. On Linux only the adds only mark,
which keeps every flush's changes, saw it. `Commnt` is outside every field
policy, so the Mac's `whitelist-violation` was the correct answer: the test's
expectation was wrong on every platform, and Linux's pass was the blindness.
Why the Mac kept the entry was not reproduced here; the fix makes the two
read the same whichever it was.

**Corrected by U1104.** The Mac's `whitelist-violation`, before this fix and
after it, came from the twins' own SQL check, not the guarded commit's
whitelist: U1104 drove the commit before this unit, `0dbe7d220`, under
SQLAlchemy 2.0 (the Mac's) and read that check's message, and under 2.1 (the
container's) `adds-only-violated`. So the platform difference was the
SQLAlchemy version, not the buffer. The buffer blindness this entry fixes was
real, but it reached the twins tests on 2.1, on Linux, alone. See
`docs/solutions/integration-issues/sqlalchemy-2-1-flushes-on-a-textual-read-so-a-reading-before-holds-pending-work.md`.

## The fix

- `registry_buffer_kept(closing)` sets aside, for the binding's open, close,
  commit or rollback of one handle, every entry another live session holds,
  and puts them back after.
- `_buffer_entries(db)` judges only the instances `db`'s session holds, or
  none.
- `forget_when_ended` drops a session's own entries when its transaction
  ends, so a raw `session.commit()` leaves nothing behind. Six tests' setup
  commits that way, and once open stopped wiping the buffer, the next
  guarded commit judged a removal already committed.

The tests that prove the adds only backstop rewrite `ColorID`, a column the
whitelist admits; the whitelist runs first, by design.

## Do this

- A guard that reads the binding's buffer must survive another handle being
  opened, closed, committed or rolled back in between. Test it with a real
  second handle, never a monkeypatched buffer.
- A backstop test writes something only the backstop refuses. A column the
  check before it refuses proves the earlier check, or proves nothing when
  that check is blind.
- A difference between platforms in a refusal's reason is a blind guard on
  one of them until shown otherwise. Find which one reads correctly before
  changing a test.
