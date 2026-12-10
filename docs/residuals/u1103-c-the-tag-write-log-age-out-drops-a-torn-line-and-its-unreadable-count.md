---
title: The tag write log's age out drops a torn line, so the report's unreadable count goes back to zero
found: at the review of #1464, U1103, 2026-12-10.
issue: no
---

**The mechanism.** When the oldest row of `tag_writes.jsonl` is past retention, the next append rewrites the log from the rows that parse (`core.tag_write_log._append`), so a torn line is dropped with the expired rows and `crate report tag-writes` stops reporting it as unreadable.

**Measured cost.** Driven by the review on a seeded log: one append took the unreadable count from 1 to 0. A crash mid append was not driven. The writes the torn line held were already uncounted, so the report understates the same writes before and after; it loses only the warning.

**Closes when:** age out keeps unparsable lines newer than the cutoff by position, or counts what it dropped. Ledger only.
