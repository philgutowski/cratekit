---
title: A track a person put on both sides of a pair since the last whole sync, read there by a sync with rekordbox skipped and taken off in rekordbox since, comes back
found: at the build of R-3057, #1872, 2026-12-24.
issue: no
---

**The mechanism.** That sync asked Tidal for nothing, so nothing is kept of the track (R-3057 keeps its own adds), and it recorded no
snapshot. The next plan finds it on Tidal alone and reads it as added there since. With no sync between the two acts it is the same.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3057: 6 put on both sides by hand, a sync with rekordbox
skipped that added 7, 6 taken off in rekordbox. The next sync put it back; taken off once more, it stayed off.

**Closes when:** a sync that records no snapshot says which tracks it read on both sides, as R-3025 moves the bases over a stop. Ledger
only: the person put it on Tidal themselves, and a second removal holds.
