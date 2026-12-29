---
title: The intake aging report dates a joined INBOX playlist by the month in its name, not its newest landing
found: at the build of #1999, U1217, 2026-12-29.
issue: no
---

**The mechanism.** `crate report intake-aging` reads an INBOX playlist's date from its name (`modules/reports/aging.py`), and a playlist a later landing joins keeps the month it first landed. `crate inbox rotate` reads the landing records instead and counts from the newest landing that added tracks, so the report can call a playlist stale that the rotation keeps.

**Measured cost.** A line in a read only report; nothing is moved on it.

**Closes when:** the report reads the date the rotation does. Ledger only.
