---
title: Wrapping the single export worker's item in parking is equivalent to leaving it outside
found: at the build of R-2191, #1171, 2026-12-01.
issue: no
---

**The mechanism.** `export.cli.handle` runs `run_export_item` inside
`account_binding.parking()`, but `run_export_items` already raises `Parked`
through `park_refused` for a session rejected at planning or at the add, so
moving the call outside the `with` changes nothing a test can see.

**Measured cost.** None to a person; the guard is belt and braces, and the
mutation row for it was dropped as equivalent rather than reported as a zero.

**Closes when:** a later card either removes the redundant wrap or gives the
single worker a path that raises a session rejection outside
`run_export_items`. Ledger only.
