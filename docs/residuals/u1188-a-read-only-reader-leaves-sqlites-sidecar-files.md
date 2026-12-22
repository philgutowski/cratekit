---
title: crate status --owed's read only opener leaves SQLite's two sidecar files beside a closed store
found: at the review of #1677, U1188, 2026-12-22.
issue: no
---

**The mechanism.** `core.private_store.read_only` opens the job and review
queues with `mode=ro`. On a store in write ahead log mode whose writer closed
cleanly, SQLite makes the `-wal` and `-shm` files to read it and leaves them
when the read only connection closes: driven, a 32768 byte `-shm` and an empty
`-wal`, both mode 0600. The brief asks for the state folder's files byte for
byte the same; the suite's `_tree` skips the sidecars, as the glance's own test
does for `jobs.read_jobs`, which has the same behaviour.

**Measured cost.** None measured: the store's own bytes are unchanged and the
sidecars are private, and the next writer uses them as its own.

**Closes when:** a reader opens with a mode that makes no sidecar where none
exists (an `immutable` read is unsafe beside a live writer, so it needs care),
or the brief's byte for byte reading is settled as the store's own bytes.
Ledger only.
