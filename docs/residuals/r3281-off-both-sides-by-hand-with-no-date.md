---
title: A track the last whole sync put on Tidal itself, taken off both sides by a person and then put back on Tidal, is taken off there again
found: at the review of R-3281, #2057, 2026-12-29.
issue: yes
---

**The mechanism.** A track is read as put back on Tidal where Tidal dates it later than the snapshot did (`plan_pair`, R-990). The
snapshot holds no date of one that sync added itself, since it was dated only by that add, and the next whole sync is what dates it. So
between the two, a later date says nothing, and the row's removal in rekordbox alone is read.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3281, with no side skipped and nothing stopped: 3 and 4 put
in rekordbox by hand and synced, `t3` then taken off Tidal and out of rekordbox by hand, and put back on Tidal later: the next
sync takes it off Tidal, and neither playlist has it. The gate shows the removal, and added once more after that it stays. Where one
more sync came first the snapshot has the date and the track is kept. `docs/GUIDE.md` says a track with no date by the last whole sync is taken
off again, of an add by a sync that stopped or skipped rekordbox (R-3046, R-3059).

**The same with no date on either side.** With no date in the snapshot, a row deleted from rekordbox with nothing left to say when, `t3` taken off by
a sync that skipped rekordbox and then put back on Tidal: the next sync takes it off Tidal again. The same before R-3281.

**Closes when:** a track the last whole sync added itself is dated in its snapshot, by Tidal's own answer to the add
(`tidal_account.answered`) or by when the sync asked, and one put back later than that stays, driven through `sync pair`. An
issue: a track a person put back leaves both playlists.
