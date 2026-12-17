---
title: intake identify over the address of a set stopped at its account gate uses up the kept mix, so the set's answer downloads again
found: at the review of #1553, U1129, 2026-12-17.
issue: no
---

**The mechanism.** The kept recording is one per address, and
`fetch.fetched` lends it to whichever pass over that address comes next.
`intake identify` over the same URL reuses it, consumes its record and
removes the folder when it ends, so the run that answers the set's gate finds
nothing kept and fetches again, as it did before U1129. The reuse itself is
sound: the recording is provably the same one.

**Measured cost.** One more download of the mix. Driven by the round one
review on fixtures: stop, `intake identify URL` (reused, one download), then
`run decide ... --continue` (two downloads). `docs/GUIDE.md` says a missing
kept copy is fetched again.

**Closes when:** a lend that will not keep (identify) leaves a kept folder
for the verb that kept it, or the record names the verb it waits for. Ledger
only: a download is none of the board bar's four costs.
