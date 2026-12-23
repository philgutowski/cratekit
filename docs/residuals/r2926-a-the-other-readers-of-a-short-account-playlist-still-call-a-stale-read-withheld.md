---
title: The other readers of an account playlist still call a stale, short read withheld, so an intake or a harvest right after a change can take part of the list and say the provider withholds the rest
found: while building R-2926, #1749, 2026-12-22.
issue: yes
---

**The mechanism.** R-2926 asks again past where a short listing ended, for the
reading `crate sync pair` plans and checks a pair from
(`playlist_listing_judged`). Every other reader of a playlist takes
`playlist_listing_or_refuse`, which compares the rows with the declared count and
asks nothing more: `intake playlist`, the label harvest, the inspiration
playlists, `sync removed`, `swipe unlist`, the twins and the mirror's downloads. A
playlist whose start is served from before a recent change reads there as tracks
the provider withholds.

**Measured cost.** Read from the code, not driven through each verb. On the
stand in the listing itself was driven: 58 declared, 8 served from offset 0 and
50 from offset 8 gives those readers 8 rows and a shortfall of 50. The live state
was measured once, two hours after a sync pair's own write. No removal by
position goes by it, since the adapter reads again and refuses.

**Closes when:** those readers ask `listing.read_is_stale` too, and each says the
read is stale and names its own retry. Each costs one or two requests on a short
playlist, so their call estimates change with it. Earns an issue: the product
says something false about tracks that are there.
