---
title: A track the last whole sync put on Tidal with no date in the answer, as the first on an empty playlist, taken off both sides and put back on Tidal, is taken off there again
found: at the review of R-3355, #2090, 2026-12-30.
issue: yes
---

**The mechanism.** What is left of R-3355. The snapshot keeps the date Tidal's answer gave the add. `tidal_account.add_tracks` gives none where the playlist had no last added date before the request, since nothing then says the date after it is later. An empty playlist has none, so every track of a playlist a sync has just made on Tidal, or first filled, is undated until the next whole sync. The same where the answer was served from before the add (R-3097).

**Measured cost.** Driven on fakes through `sync pair` with an answer that gives no date: 3 and 4 put in by hand and synced, `t3` taken off both sides and put back on Tidal: the next sync takes it off there and neither side has it, as before R-3355. Added once more after that it stays, and one more whole sync before the removal keeps it. That a real empty playlist gives no date was read in the client and not measured.

**Closes when:** the first tracks put on a playlist known to be empty are dated by its date after the add, any date there being from after it, driven through `sync pair`. An issue: a track a person put back leaves both playlists, with no sync stopped or skipped.
