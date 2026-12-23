---
title: `sync removed` takes another synced playlist's old list as lacking a track that is on it, and the set proof a list that lacks nothing recorded as the whole set
found: while building R-2998, #1817, 2026-12-23.
issue: no
---

**The mechanism.** R-2998 asks once more where a recorded track is missing. Two claims rest on a
list where none is, and ask nothing:

- "On no other synced playlist" is read off every other one. A track taken off its downloaded
  playlist and put on another, one taken off that other in the same while, is missing from the
  other's old list, which is as long as its count, and nothing recorded says it should be there.
- A set whose recorded tracks are all on the old list is filed as taken though a track put on it by
  hand since, one taken off for it, is on neither that list nor in the library.

**Measured cost.** Not driven. The first would offer the track's row for removal at a gate that names
it, the second would mark the set as taken with a track nobody was shown. Asking costs a request for
each other synced playlist on every run that finds a removal, hundreds on a large account, and one
for each set proven. The provider serving this state was never seen live.

**Closes when:** each is asked where the claim is about to be used: the other playlists only once a row
would be offered, and the set only once it is proven. Ledger only until it is driven.
