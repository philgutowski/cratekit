---
title: A set take off that landed while the account's read back lagged stays recorded, so a corrected list naming the track again never adds it back
found: at the review of #1608, U1151, round two, 2026-12-19.
issue: no
---

**The mechanism.** `export set --prune` forgets a track only after
`remove_tracks` answers that it is off. When the removal lands but the
adapter's read back does not catch up, the adapter refuses `read-back-differs`
saying it may have landed, and nothing is forgotten. The track is then off the
playlist and still in the set's `added`, which every later run reads as a
person's removal: a `--prune` rerun says it is left in the record, and a line
naming it again says `taken-off` and does not put it back. Round one's fix
chose this side on purpose: from the account alone it cannot be told from a
track a person took off, which must never be put back.

**Measured cost.** Driven at round two with the fake account's removal wrapped
to land and then raise the adapter's lagged refusal: the track is never
re-added by the verb. The screen says it stays recorded, and adding it by hand
in the player works. How often the read back lags past its rereads is measured
only by the adapter's own lag tests.

**Closes when:** a lagged removal is recorded as possibly landed, and a later
`--prune` run that reads the track off the playlist forgets it as this verb's
own. Ledger only: the screen says it and nothing is lost.
