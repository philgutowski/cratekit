---
title: An error nothing expected inside one item of a job keeps its sentence and no traceback
found: at the build of #2008, U1226, 2026-12-29.
issue: no
---

**The mechanism.** The job driver turns whatever one item raises into that item's cause in `core/jobs_drive.py`, so the other items go on. It keeps the type and the words. The traceback file U1226 added is written where the dispatcher and the sync pass convert, in `cli/faults.py`, and `core` may not import `cli`.

**Measured cost.** Read, not driven. A download or a landing whose one item fails on a defect says what was raised and never where, at night as by day.

**Closes when:** an item's fault keeps its traceback the way a verb's does, with the same cutting. Ledger only: no such fault was met since the night began.
