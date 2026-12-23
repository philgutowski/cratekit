---
title: An old account list as long as its count is still planned from where only its first track was swapped, where the read from its second track is old too, or more than six hours after the pair's last sync
found: while building R-2942, #1771, 2026-12-23.
issue: no
---

**The mechanism.** `listing.start_is_stale` asks one read from offset 1 of a
listing as long as its count, for a pair synced under `LATELY` ago whose listing
is not what that sync left. Three shapes pass it. A swap of the first track
alone, since every later offset serves the tracks the old list holds too, as
R-2940 records of a short listing. A read from offset 1 as stale as the one from
the start. And a stale read more than six hours after the write, which is not
asked about at all; the longest one measured was two hours.

**Measured cost.** The first driven on the stand in: `a, b, c` served where
`d, b, c` stands reads as right. The pair is then planned from it as before
R-2942, the added track taken out of rekordbox and the removed one put back,
both shown at the gate. None was seen live.

**Closes when:** A297's readings (#1748) show that the version tag of a stale
read differs from the playlist's current one, which would tell all three. Ledger
only until then: no read known today tells them apart.
