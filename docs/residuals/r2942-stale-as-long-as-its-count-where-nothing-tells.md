---
title: An old account list as long as its count is still planned from where only its first track was swapped, where the read from its second track is old too, or more than six hours after the pair's last sync
found: while building R-2942, #1771, 2026-12-23.
issue: yes
---

**The mechanism.** `listing.start_is_stale` asks one read from offset 1, or
from where a long list first differs, of a listing as long as its count, for a pair synced under `LATELY` ago whose listing
is not what that sync left. Three shapes pass it. A swap of the first track
alone, since every later offset serves the tracks the old list holds too, as
R-2940 records of a short listing. A read from offset 1 as stale as the one from
the start. And a stale read more than six hours after the write, which is not
asked about at all; the longest one measured was two hours.

**Measured cost.** The first driven through the verb on the stand in: a pair of
three whose opening track was swapped in rekordbox, synced, then the old three
served. The next sync took the new opening track out of the rekordbox playlist and
put the old one back; the account kept the new list. The gate shows the change. The
same before R-2942. None was seen live.

**Closes when:** A297's readings (#1748) show that the version tag of a stale read
differs from the playlist's current one, which would tell all three. Without that,
the first closes by holding a pair whose list differs from what its last sync left
in the first track alone, for the same six hours, which also holds a person's own
swap of that one track on the account until then. Earns an issue: a playlist loses
a track nobody removed.
