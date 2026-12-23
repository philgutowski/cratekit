---
title: A prune about to call a track already off says a playlist whose first item is a video was served stale, every time
found: at the review of #1801, R-2979, 2026-12-23.
issue: no
---

**The mechanism.** The read from past the start compares places in the track listing. Were a video to
hold a place there and be left out of the page, as a withheld track is, one at the very start moves
every later place, so the answer never matches.

**Measured cost.** Driven at the review on the adapter over a stand in where a video holds a place:
the plan says to wait a few minutes each time. Whether Tidal's track listing gives a video a place is
unmeasured. The removal already refuses any playlist holding a video, so nothing that worked stops.

**Closes when:** a playlist declaring a video is not asked, or is refused as the removal refuses it.
Ledger only.
