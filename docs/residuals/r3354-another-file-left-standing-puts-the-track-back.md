---
title: Where two files of one recording stand in a paired playlist and the track is taken off Tidal, the sync after next puts it back there for the file left
found: at the review of R-3354, #2089, 2026-12-30.
issue: yes
---

**The mechanism.** One file is read as the track, and the other as a row with no account track, since one track is one row (`plan_pair`, "is already the account track it matches"). The first is taken out as its track went. The snapshot recorded then holds the other as a row of no track, so the next sync matches it to the track and reads an addition.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3354, with no side skipped and nothing stopped: a pair synced as 1, 2, 3, 4; 9, of 3's recording, added beside 3, and synced; `t3` taken off Tidal. The next sync takes 3 out and leaves 9, and the one after puts `t3` on Tidal again, undoing the person's removal. The gate shows the addition. Taken off once more, it stays off.

**Closes when:** the row left is read as of the track a person took off, or the gate says the track comes back for it. An issue: an ordinary sync undoes what a person removed.
