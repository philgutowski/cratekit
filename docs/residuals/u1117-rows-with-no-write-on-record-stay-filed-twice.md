---
title: A row whose genre Cratekit wrote before the tag write log, with no hand mark or retag answer, is never offered by the backfill
found: in the build of #1518, U1117, 2026-12-12.
issue: no
---

**The mechanism.** `crate adopt backfill` offers a row only on a write on record: the tag write log (from U1103, 2026-12-10, kept 90 days), the file's genre hand mark, or an accepted `tag retag` answer. A row given its genre earlier by `tag rows` from a file a catalogue answer filled, or by `tag folder`, has none, so it is listed `no-write-on-record` and stays in Electronica / Other beside its folder.

**Measured cost.** Unmeasured until the attended rehearsal counts the plan's `no-write-on-record` rows against the about 950 the card names.

**Closes when:** the attended sitting reads the count; a person may then move such rows by hand or ask for a wider rule. Ledger only.
