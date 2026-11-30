---
title: The listing doctor and setup make of each backup destination has no timeout, where doctor's other probes stop at ten seconds
found: at the review of #1107, U977, round one, 2026-11-30.
issue: no
---

**The mechanism.** `doctor_model.Probes.backup_runner` runs the backup's own
`subprocess_runner`, which sets no timeout, so a remote that hangs holds
`crate doctor` and `crate setup` as long as rclone waits. Setup lists both
destinations and then runs doctor, which lists them again.

**Measured cost.** Not driven: no hanging remote was available here.

**Closes when:** the probe runs with a timeout and a timed out listing reads
as unread. Ledger only.
