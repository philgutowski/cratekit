---
title: Plain intake missing over a kept copy says fewer tracks than the copy holds and offers a second download over it
found: at the review of #1507, U1114, 2026-12-11.
issue: no
---

**The mechanism.** When `intake missing` keeps a list's earlier copy (`_earlier_copy_kept` in `src/cratekit/intake/missing_cli.py`), its `written` count and its next step are the list read now, while the file is the copy. Run alone, not under `sync land`, it says "2 missing track(s) written to LIST; next: crate acquire download LIST" over a file of 3, and that command queues a second download job over all three.

**Measured cost.** Driven by the reviewer to the queue, not to a fetch. `sync land`, the path a pass takes, finds the existing job by the copy's path and never runs that command. A person running the plain verb and then its next step would queue a second download of the copy.

**Closes when:** the plain verb, keeping a copy, names the copy's own count and the existing download job's resume instead of a new download. Ledger only.
