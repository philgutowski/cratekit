---
title: An order a stopped sync pair kept past its run is not read once that run's steps file is lost and the run is continued
found: round two's review of R-3021, #1837, 2026-12-23.
issue: no
---

**The mechanism.** `_Reader.stopped` takes a run's own steps over what the run carried under the same
plan. Where the steps file is deleted or does not read and the plan is still held, a continue
begins fresh steps, which lack the order the carried record holds, and they are the ones read.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3021: 1, 3, 2 owed, the
steps file gone, the run continued and its add landed and raised. The next sync put rekordbox
back to 1, 2, 3. No track is lost. The lost file was planted; nothing found loses it alone.

**Closes when:** a run's fresh steps are read beside what it carried, not in its place. Ledger
only: it needs a state file lost from under a held plan.
