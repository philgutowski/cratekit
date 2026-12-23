---
title: One track new at the very front of an account playlist, served stale, still reads as a withheld track
found: while building R-2926, #1749, 2026-12-22.
issue: no
---

**The mechanism.** `listing.read_is_stale` looks for tracks a short listing does
not hold, from offsets after its start. When the one missing track is the first
one, every later offset serves the listing's own tracks in its own order, as it
would past a first track the account cannot play. Only a read from offset 0 could
show it, and that is the read being served stale.

**Measured cost.** Driven on the stand in: 58 declared, the 57 old ones served
from offset 0, one new at the front, read as withheld. Two or more in front, or
one anywhere else, read as stale. `crate sync pair` then says one track is
withheld, removes and orders nothing on the account and leaves the snapshot
where it was, so an order still owed stays owed; it does record the links it
matched and say the pair synced, as for any withheld track. Reachability with
one track is unmeasured live.
Beside `r2926-a`, whose readers do not ask at all.

**Closes when:** a sitting's readings (A297) name something else that differs, such
as the version tag of a read from offset 0 beside one from a later offset. Ledger
only: nothing is lost, and no read known today tells the two apart.
