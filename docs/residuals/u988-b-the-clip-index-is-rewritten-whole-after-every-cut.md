---
title: The swipe clip index is rewritten whole after every cut, so a first run over the library writes gigabytes of index
found: at the review of #1152, U988, 2026-12-01.
issue: no
---

**The mechanism.** `swipe.clips.cut_all` writes `index.json` whole, atomically and fsynced, after every track, so a stopped run resumes where it left off. Its size grows with the clips held, so the total written grows with the square of the row count.

**Measured cost.** Measured by the review at 20,000 entries: 3.84 MB and 0.132 s per write, about 38 GB written to the boot disk and 22 minutes over a first `--all` of 20,000 rows, against about 10.5 hours of cutting. Disk wear and time; nothing is lost.

**Closes when:** the index is appended to or written every N tracks and on stop, keeping the resume. Ledger only.
