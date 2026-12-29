---
title: A store's rollback journal is not among the files the mirror leaves out
found: at the review of #2013, U1231, 2026-12-29.
issue: no
---

**The mechanism.** SQLite keeps a `-journal` file beside a database for a moment
while a new store is turned to write-ahead mode, and the inventory's suffixes
name only `-wal` and `-shm`. A backup whose walk meets that moment sends or
misses the file as any other.

**Measured cost.** Seen once per store, at its creation, under `strace`. With a
store held in rollback mode by hand the journal was sent and archived by the next
run; no backup failed and the copy was whole. A journal found gone and there
again would refuse the archive as any path does.

**Closes when:** the stores' excludes name `-journal` too. Ledger only.
