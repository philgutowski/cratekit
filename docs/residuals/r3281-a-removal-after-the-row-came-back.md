---
title: A track put back on Tidal whose row a sync that skipped rekordbox found there again, taken out of rekordbox since, comes back where the last whole sync dated it
found: building R-3281, #2057, 2026-12-29.
issue: no
---

**The mechanism.** The next plan reads the track as put back on Tidal by its date, later than the snapshot's, and weighs that against
when the row left rekordbox. It reads that moment off the memberships the snapshot held alone (`plan_pair`), so off the first
removal, the sync's own, and never off the later one a person made of the row that came in since. What R-3281 keeps of a row a sync
took out is let go once a sync finds the row there again by a person's hand.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3281: a pair synced as 1, 2, 3, 4 with its dates, `t3` taken
off Tidal, a sync with Tidal skipped, `t3` put back on Tidal and its row, or another row of its recording, put back in rekordbox
by hand, a sync with rekordbox skipped, then that row taken out by hand: the next sync puts row 3 in rekordbox again. Taken
out once more after that, it stays off both sides. Where the snapshot held no date it goes at once.

**The same the other way about.** Row 3 taken out of rekordbox by hand before `t3` was taken off Tidal, a sync with Tidal skipped, `t3` put back, a second such
sync that put row 3 in, then `t3` taken off Tidal: the next sync puts it on Tidal again, since no sync had taken that row out and nothing says that one put
it in. The same before R-3281, and only where the snapshot held a date.

**With two rows of one recording.** 3 and 9 both in the playlist, `t3` taken off Tidal, a sync with Tidal skipped that took 3 out and left 9,
`t3` put back, another sync, then 9 taken out by hand: the track stays on both sides. With no sync between the last two it goes.

**Closes when:** the removal is read off every membership of that track the playlist has had since the snapshot. Ledger only, as R-3066 is: nothing is
lost, and a second removal holds.
