---
title: A set renamed with a number whose rename playlist redate cut short is held by every rerun, its job left on the old name for a person
found: at the review of round two of #1452, U1097, 2026-12-10.
issue: no
---

**The mechanism.** A set whose new name another playlist already held is
renamed `... may 26 2`. If the run stops part way (the account refuses that set,
or the job store fails after the rekordbox commit), a rerun finds nothing
carrying the old name and the new name held both bare and numbered, and nothing
records which number this set took, so `redate._numbers` holds it `referenced`
rather than guess. Its job keeps the old frozen name, and its account playlist
its old title, until a person moves them.

**Measured cost.** Driven in `tests/test_playlist_redate.py`: the rerun lists the
job with the reason and writes nothing; no wrong rename is made. A later landing
of that set finds its INBOX and INSPIRATION playlists by the old frozen name,
which no playlist carries, and makes a new one.

**Closes when:** the run records each set's numbered name before it writes (the
session record or the job) and a rerun reads it. Ledger only: it needs a set
numbered past another playlist and a failure in the same run, and the run says so.
