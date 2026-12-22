---
title: crate organize says no mirrored playlist was changed when a playlist's listing could not be read, and files its batch
found: at the review of #1745, R-2917, 2026-12-22.
issue: no
---

**The mechanism.** The account mirror's edit reading (`src/cratekit/organize/account_mirror.py`)
reads a playlist whose listing fails as its snapshot, carrying no edit, and names no failure on
the `mirror-edits` step, whose line then reads that no mirrored playlist was changed. When that
playlist is an INBOX batch due to rotate, the same run files the batch with the edit untaken. The
same holds when the whole account cannot be read: that step is refused by name and the rotation
goes ahead. Since R-2917 neither loses the edit: the next run that reads the playlist keeps it on
the account and names it.

**Measured cost.** One edit made again by hand per failed read, and one untrue line. Read in the
code and by the reviewer's drive; how often one listing alone fails is not measured.

**Closes when:** the step names each playlist it could not read, and a rotation that would move
such a batch waits for the next run. Ledger only: the edit is kept and named on the next run.
