---
title: A backup asked for during a write that lasts over two minutes is refused, not kept for later
found: at the build of #2022, U1237, 2026-12-29.
issue: no
---

**The mechanism.** A database portion waits `WAIT_SECONDS`, 120, for a guarded write to end (`modules/tools/backup_alone.py`), then refuses `session-lock-held`. A landing a phone approves holds backups off from the answer to the end of the landing, so a large one can outlast the wait. The backup is not queued again by itself.

**Measured cost.** The last backup's age stands until the next backup: when rekordbox next quits, on the app's schedule, or by hand. Nothing half copied is sent.

**Closes when:** the menu bar app runs a refused backup again once the write ends. Ledger only.
