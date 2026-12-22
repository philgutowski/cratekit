---
title: The registry declares db_metadata for analyze restamp, whose worker writes no database row
found: at the build of #1681, U1178, 2026-12-22.
issue: no
---

**The mechanism.** `analyze.restamp` in `cli/registry_pipeline.py` writes
`files` and `db_metadata`, but its worker writes only the energy level file
tag and every report says `db_written: false` (U58). The coverage guard reads
the registry, so it holds the verb on its exemption list with that reason.

**Measured cost.** None to a person: a declared write never performed, read
by the guard as a verb to account for.

**Closes when:** the registry entry drops `db_metadata`, and the exemption
with it. Ledger only.
