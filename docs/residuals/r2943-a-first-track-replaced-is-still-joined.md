---
title: An account playlist whose first track alone was replaced, both reads starting stale, is still joined to its current tail and planned from
found: at the review of R-2943, #1772, 2026-12-23.
issue: no
---

**The mechanism.** The walk now proves the first answer from its second track, so a
start from before a change is caught wherever it differs but at the first place.
When the window and the unpaged read both serve the old first track, and every
other place stands as it did, no later offset shows it. Beside a right count and
new tracks past the first page, the listing reads as whole. It is the front track of
R-2940 without a withheld one beside it, and of R-2964 past the first page.

**Measured cost.** Driven on the stand in: 150 tracks, the first replaced and one
put on the end, 151 declared, both reads from offset 0 stale. The listing is the old
first track and the current rest, and `crate sync pair` would plan from it: 140 of
20,000 made up histories with both starts stale, the same before R-2943. Not seen
live, and only a read from offset 0 could show it, which is the read served stale.

**Closes when:** a sitting finds another read of the first place that is current
while the listing is stale, as R-2940 waits on. Ledger only until then.
