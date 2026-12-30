---
title: A row put in after its track was taken off Tidal is taken out where the one sync between wrote something and read a short Tidal list, or skipped a side with no answer on whether Tidal offers the track
found: at the review of R-3386, #2107, 2026-12-30.
issue: yes
---

**The mechanism.** `pair_write._keep_rows_seen` keeps no row as seen beside a track a person is known to have taken off (`PairPlan.person_took`). A sync that read a list shorter than Tidal's count, or got no answer on whether Tidal still offers the track, knows of none, so it names the row put in since as seen beside its track. The next whole sync reads it as standing before the track went.

**Measured cost.** Driven on fakes through `sync pair`, the same before this card: a pair synced as 1, 2, 3, 4; `t3` taken off Tidal; 9, of 3's recording, put in for 3, or put in again; 5 added, so that sync has something to write; Tidal counting one more than it lists at that sync, whole or with either side skipped, or no answer on the offer at one that skipped a side. The next whole sync takes 9 out, and neither playlist has the track; its file and its row in the collection stay. How often Tidal counts one more than it lists is not measured.

**Closes when:** such a sync does not name as seen a row whose track the account did not list and it cannot say was withdrawn, with a track the service withdrew and offers again still no person's removal (R-3095). An issue, though it needs that one sync between, since the track is left on neither playlist.
