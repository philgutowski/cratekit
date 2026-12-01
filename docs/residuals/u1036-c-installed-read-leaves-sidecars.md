---
title: The read only answers store reads leave a wal and shm file beside the store
found: at the review of #1280, U1036, 2026-12-01.
issue: no
---

**The mechanism.** `swipe.status._read_only` opens the store with `mode=ro`; the store is in WAL mode, so SQLite makes `answers.db-shm` and `answers.db-wal` beside it. `crate swipe serve --installed` says it writes nothing, and `crate status`'s swipe read (U1009) has the same shape.

**Measured cost.** Driven: two sidecar files, no data written. No user cost found.

**Closes when:** the reads use a form that makes no sidecar, or the wording says what is made.
