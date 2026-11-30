---
title: The label worker makes its review store under an absent library root before the catalogue open parks
found: at the review of R-2138, #1129, 2026-11-30.
issue: no
---

**The mechanism.** `label.cli.handle` opens `review.open_store(cfg)` before
`catalogue.resolve`, so with the library root away the store is created
under the absent root and only then does the binding refuse
`library-volume-unmounted` and park the job.

**Measured cost.** Driven at the review: `sync labels --job` with the root
renamed away parked correctly, exit 22, after making the review queue
database under the absent root, a state file where the volume should mount.
The base was not driven; the order predates R-2138.

**Closes when:** the worker asks the library's presence, or opens the
catalogue, before it opens the review store. Ledger only.
