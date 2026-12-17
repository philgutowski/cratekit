---
title: A track two sets miss is downloaded twice when the first set stops on a refusal before its landing
found: at the review of the U1135 branch, #1560, 2026-12-17.
issue: no
---

**The mechanism.** `intake land-set` reads each set's missing list against the
library and the set's own folder only. When the first set stops on a refusal
(two files `name apply` would give one name, a failed rehearsal), the run goes
on to the next, whose missing list still lacks the shared track, so it is
downloaded again into the second set's folder. A set that waits at its gate
ends the run, so this does not happen then.

**Measured cost.** Driven at review: the fake adapter fetched the shared track
twice and both set folders held a copy. Whether the first set's later landing
files a second copy into the library was not driven (the native landing was
stood in), so that cost is unmeasured. Two uploads of one mix share most
tracks, so the shape is reachable.

**Closes when:** a set's missing list counts a file another set's folder holds
as staged and names it, or the later landing is shown to refuse or skip a copy
the library already holds. Ledger only until the landing's cost is measured.
