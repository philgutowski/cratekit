---
title: The call estimate of a sync pair falls short where a playlist's count is stale and low, and for a left out pair with withheld tracks
found: at the review of R-2943, #1772, 2026-12-23.
issue: no
---

**The mechanism.** `pair_calls.unpaged_calls` counts by the tracks declared, and a
read that goes on past a low count takes more. `unread_pairs` is given each left out
playlist's count alone, so the requests a withheld track costs are not in it, and
since R-2943 those grow with the playlist, one for each full page.

**Measured cost.** On made up playlists: 130 tracks at a count of 100 ask 7 calls
with 6 expected (6 and 5 before R-2943), and 543 tracks with 3 withheld ask 21 with
14 expected (15 and 13 before). A `--calls` ceiling named from the estimate may then
stop a run part way, which its continue finishes. The check's own estimate of a
playlist read right at a right count is never short.

**Closes when:** `unread_pairs` is given what the last read of each playlist
withheld. Ledger only: a forecast, and nothing is lost when it is short.
