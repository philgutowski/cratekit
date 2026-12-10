---
title: A snapshot marker uploaded in the moment the watch stops it is said to be unwritten
found: at the review of #1463, U1102, 2026-12-10.
issue: no
---

**The mechanism.** `run_watched` in `src/cratekit/modules/tools/backup_watch.py`
reports -15 for a command it stopped that exited zero, so `run_backup` reads the
identity marker as not written and the refusal says the copy is not marked and
a restore does not pull it unless named. If `rclone touch` finished writing the
marker in the stop window, the marker is on the remote and the default restore
walk does pull that snapshot, whose database is whole (the fingerprint is asked
before the marker).

**Measured cost.** Driven at review round two with a stand in command that
writes its file and exits zero on SIGTERM. Reachability with real rclone is
unmeasured: the touch must complete inside the stop. A person is told a
restore will not pull a snapshot it would pull, and that snapshot is sound.

**Closes when:** a stopped command that exited zero keeps its own code, or the
refusal says the marker's state is unknown when the marker command was the one
stopped. Ledger only: a wording over a sound snapshot.
