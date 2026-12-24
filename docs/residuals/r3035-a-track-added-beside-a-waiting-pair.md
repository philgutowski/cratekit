---
title: A track a sync adds beside a pair waiting for its own earlier add, taken off on Tidal before the next right list, comes back
found: at the build of R-3035, #1846, 2026-12-24.
issue: no
---

**The mechanism.** While a track a stopped write asked for may be on Tidal unlisted, the pair is
left pending and no snapshot is recorded (R-3035). A track another sync adds meanwhile is then in no
base. Where the list read after that add shows it, the pair is recorded at once. Where that list is
old too, nothing says so, and a person who takes the new track off on Tidal, or in rekordbox, before
the next right list has it read as an addition of the other side. Any pair left pending pays this
(R-2941); a waiting one is a new way to be pending.

**Measured cost.** Driven on fakes through `sync pair`, 250 random stops with old lists between and a
person's edits: 2 end with such a track back where `main` keeps it off, and 35 end right where
`main` does not. It needs the failure, the removal, an old list even after a second add, and that
second track taken off before the next sync. Taken off once more after the pair syncs, it stays off.

**Closes when:** a pair left pending keeps which tracks it is known to have put on both sides, and the
next plan reads one gone from one side as taken off. Ledger only: the pair is said to be pending, and
nothing is said to be synced.
