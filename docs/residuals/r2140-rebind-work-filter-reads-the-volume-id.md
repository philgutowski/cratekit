---
title: The rebind finds a library's account work by its volume id, not by the binding's state path
found: at the review of #1130, R-2140, 2026-11-30.
issue: no
---

**The mechanism.** `cli/verbs/account.py` `_account_work` keeps a job when its
`library_id` equals `cfg.library.volume_id`, as `cli/sync_land.py` filters
backups. The binding record is found by the library's state path. A job frozen
under an earlier `volume_id` of the same library is neither refused over nor
retired by the rebind, and would run on the next account.

**Measured cost.** Driven at review: the same configuration with
`library.volume_id` replaced read no work while the record path was the same.
No producer of a `volume_id` change with account work queued was driven, so
reachability is unmeasured.

**Closes when:** the rebind and the job record agree on one identity of the
library, or a job under another volume id of the same library is counted, with
a test.
