---
title: A fork of a library whose rekordbox database sits outside the library root is not driven by a test
found: at the build of #1105, U975, 2026-11-30.
issue: no
---

**The mechanism.** The fork's database half is the restore's own plan,
`backup.plan_restore` with the target as its target, so a database outside
the root lands on the fork under its own name at the drive's top, and an
analysis share outside the root is pulled from the backup's share mirror
beside it. `tests/test_fork.py` builds a library whose database is under the
root only.

**Measured cost.** Not driven. The second person's `crate setup` asks where
the database is, so a database at the fork's top is found by its answer;
whether rekordbox on the second Mac opens it there is the attended check's.

**Closes when:** a fork of a library in the outside layout is driven in the
suite, the database and the share read back on the fork, or the attended
sitting proves it.
