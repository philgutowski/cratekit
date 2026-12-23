---
title: label prune and export prune read a stale playlist as long as its count as whole, so an approved prune records a track still on it as taken off and never plans it again
found: at the review of #1793, R-2974, 2026-12-23.
issue: yes
---

**The mechanism.** R-2974 made both prunes refuse a playlist served stale, judged by
`listing.read_is_stale`, which asks again only where a listing is short of its count. After a
change that adds as many tracks as it removes, the old tracks are as many as the new count, so the
listing reads as whole. A track to take off that is missing from it is planned as already off, and
the removal's own read, stale the same way, vouches for it. This is the shape R-2942 closed for
`crate sync pair` alone; R-2964 and R-2970 are what is left of it there, never of a prune.

**Measured cost.** Driven through both acts of `label prune` on the adapter over a fake provider,
two tracks swapped and four declared: the gate said two tracks were already off, the approval ended
clean, both stayed on the playlist, and the record moved them to pruned, so the next prune planned
nothing. The branch and its base do the same. The provider serving this state was set on the fake,
never seen live.

**Closes when:** a prune about to call a track already off asks once more from past the start
(`listing.start_is_stale`) and refuses a stale answer, a plan with nothing already off asking
nothing more. It earns an issue because the record then says a removal that never happened.
