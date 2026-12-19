---
title: A landing a restored database undid reads already removed in intake unland, while delete review reads it rolled back
found: at round two of the review of #1613, U1156, 2026-12-19.
issue: no
---

**The mechanism.** `recorded_gone` takes any id a landing's record of this database names as a row this library held, so a gone landed row answers `no effect, already removed`. A landing undone by a database put back (a restore, a bare metal recovery, a hand copy) leaves the same shape, and `crate delete review` reads that landing as rolled back (R-1844) and keeps its file.

**Measured cost.** Driven by the review with a hand copy of the database: unland reports the row already removed and exits OK, and the landed file stays in the processed tree with nothing offering it to the Trash. The row is out of the collection, as asked, and R-1844 decided keeping a rolled back landing's file costs nothing; what is false is the reason given.

**Closes when:** a gone row only a landing names is read through `landed_absences`' standing test, and one whose landing does not stand gets its own no effect reason, its landing undone and its file kept. Ledger only.
