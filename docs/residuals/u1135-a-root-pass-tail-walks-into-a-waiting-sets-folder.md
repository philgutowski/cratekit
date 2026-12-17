---
title: A pass whose tail runs over download staging may walk into a set's own folder waiting at its gate
found: at the review of the U1135 branch, #1560, 2026-12-17.
issue: no
---

**The mechanism.** `intake land-set` keeps each set's files in `set-JOB`
inside download staging until its landing is applied. `sync land` and `label
sync --go` run their tail over staging itself; a real `tag folder
--queue-only` over staging queued a waiting set's files beside the pass's own,
and `name apply` walks the folder tree too. The landing of staging takes its
top level only, so no set file is landed by the pass. Bandcamp batch folders
inside staging had this shape before this unit.

**Measured cost.** Not driven past the queue (the tag job would search the
catalogues): a set's files may be tagged or renamed by another pass, which at
worst moves its waiting gate's digest, read `decision-stale` at its apply and
planned again by running `intake land-set` again. Unmeasured.

**Closes when:** the tail's walks over staging leave its subfolders out, or a
pass refuses beside a set folder holding files. Ledger only until a cost is
driven.
