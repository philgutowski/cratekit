---
title: A pair left empty on Tidal by a second sync with rekordbox skipped waits up to six hours for a track a person then puts back there alone
found: at the review of R-3057, #1872, 2026-12-24.
issue: no
---

**The mechanism.** The second sync took off a track the first had put there, the only one on the list. A list of that track alone is
then the list from before the removal as well, so the plan leaves the pair out for six hours (`pair_held.left_by`, R-3026), as it does where
that first add raised.

**Measured cost.** Driven on fakes through `sync pair`: the pair is named as not synced, the message is true, nothing is written, and past the six hours both sides hold
the track. Before R-3057 the next sync added it at once, since the removal had not been made.

**Closes when:** such a list is told by Tidal's date of the track, later than the removal. Ledger only: nothing is lost, and it ends by itself.
