---
title: A database path written with a dot dot segment passes the backup exclude guard for the share and the database
found: at the review of #1541, U1124, 2026-12-16.
issue: no
---

**The mechanism.** `_backup_exclude_refusal` takes the database path relative
to the root with `Path.relative_to`, without normalizing it, while the
containment check reads it through `is_inside`, which does. With `db_path =
<root>/x/../db/master.db` and `exclude = ["db/share"]`, the config loads and the
walk leaves out `db/share`. `_library_excludes` has the same gap, emitting
`/x/../db/master.db`, which matches nothing, which predates U1124.

**Measured cost.** Driven by round two's review on a fixture config. The
producer is a hand edited database path; the wizard writes a plain one, so how
reachable it is was not measured.

**Closes when:** the database path is normalized once where the config is
loaded, or refused when it is not plain. Ledger only: the producer is a hand
edited non standard spelling, as with the state folder's.
