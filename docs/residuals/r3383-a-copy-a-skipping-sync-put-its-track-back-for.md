---
title: A track taken off Tidal once more comes back where a sync that skipped rekordbox had put it back there for a second copy of its row
found: at the review of R-3383, #2105, 2026-12-30.
issue: no
---

**The mechanism.** A second copy added after the track went is a person's, so the sync leaves it out of the memberships it keeps as seen (`PairStore.saw_copies`), and puts the track back on Tidal for it. With rekordbox skipped no snapshot moves, and nothing then says that this sync had the copy and the track together. Its own add names no membership either where a row stands twice, so R-3067's reading of a track taken off after a sync's own add passes it by.

**Measured cost.** Driven on fakes through `sync pair`: a pair synced as 1, 2, 3, 4; `t3` taken off Tidal, 3 added once more, a sync that skipped rekordbox, which puts `t3` back, and `t3` taken off again. The next sync puts it back, each time while rekordbox is skipped, and once more at the next whole sync. The unchanged code took both copies out at the next sync that wrote rekordbox. The same with 9, of 3's recording, put in for 3 and then added once more. Taken off after a whole sync it stays off.

**Closes when:** a sync's own add of a track whose row stands twice says which memberships it was for, and only where Tidal's list is known to be from after that add, or a late list would take a person's row out. Ledger only: a skipped sync has to come before it, and the track is left on both sides.
