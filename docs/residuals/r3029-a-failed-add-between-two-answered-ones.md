---
title: A track Tidal refuses, asked for by one sync pair run that was answered, failed and was answered again, holds the pair for six hours from the last of the three
found: at round two's review of R-3029, #1843, 2026-12-24.
issue: no
---

**The mechanism.** A run's step keeps one record a track. `mark_asked` writes a failed request's bare
time over what the run's earlier answered add left there, so where the run is then continued and
answered, that add reads as the first and takes its own time, not the failure's.

**Measured cost.** Driven on fakes through `sync pair`: 3 refused, its run answered at 0 hours with
the read back failed, failed at 5 and answered at 10. The pair is pending until 16 hours, where the
guide's six hours after the failure end at 11. Before R-3029 the first right reading after 10
settled it. Nothing is lost, and it needs a new failure and two continues of one run.

**Closes when:** a failed request's time is kept beside what an answered add left, not in its place.
Ledger only.
