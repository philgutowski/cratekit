---
title: A track the last whole sync held, taken off Tidal by a sync pair that then stopped and put back there by a person, is taken off again where that run is continued
found: at the review of R-3057, #1872, 2026-12-24.
issue: yes
---

**The mechanism.** A continued run writes the plan its gates showed. The check before the write (`sync/pair_check.check`) reads what the
playlist holds, and a track the plan takes off may be there or not, so one put back since is asked off
again. Since R-3057 a track a sync itself put there is told by Tidal dating it other than the plan read (`own_adds_off`), and the run is refused. No other removal is.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3057: a track the snapshot held, off in rekordbox, the next
sync's removal landed and the run stopped after it, the track put back on Tidal, the run continued. It is taken off Tidal and
is on neither side. The same where that sync's next add failed instead. A new sync in place of the continue keeps it, where the snapshot held a Tidal date
for it; with none it goes either way, as R-3059 says.

**Closes when:** the check reads the date of every track the plan takes off, as it does of those. Earns an issue by the board bar's
(a): a track a person added is taken off their playlist.
