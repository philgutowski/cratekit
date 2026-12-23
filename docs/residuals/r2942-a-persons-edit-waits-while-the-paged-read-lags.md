---
title: A person's edit of an account playlist waits, called an old read, while the paged read lags it and the unpaged read is current
found: at the review of R-2942, #1771, 2026-12-23.
issue: no
---

**The mechanism.** Where the paged and unpaged reads differ and the unpaged one
holds the count, it is the listing (U226). For six hours after a pair's sync a
listing unlike what that sync left is asked about once more by an offset
(`listing.start_is_stale`). If reads by offset lag as the paged read does, the
answer is the old list and disagrees, and nothing says which of the two is old.

**Measured cost.** Driven at the review: a pair of three, then a swap, an
addition and a reorder on the account, every paged read old and the unpaged one
right. Each was left out until the lag ended, where before R-2942 each synced,
and the message calls the served list the older one. Nothing is written or lost,
and the retry is named. The one paged lag measured was 13 minutes; whether a read
from offset 1 lags with it is unmeasured.

**Closes when:** A297's readings (#1748) say which read is current after a change.
Ledger only: an edit syncs some minutes later than it could.
