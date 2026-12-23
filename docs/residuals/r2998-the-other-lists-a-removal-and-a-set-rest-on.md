---
title: `sync removed` takes another synced playlist's old list as lacking a track that is on it, and the set proof a list that lacks nothing recorded as the whole set
found: while building R-2998, #1817, 2026-12-23.
issue: yes
---

**The mechanism.** R-2998 asks once more where a recorded track is missing. Two claims rest on a
list where none is, and ask nothing:

- "On no other synced playlist" is read off every other one. A track taken off its downloaded
  playlist and put on another, one taken off that other in the same while, is missing from the
  other's old list, which is as long as its count, and nothing recorded says it should be there.
- A set whose recorded tracks are all on the old list is filed as taken though a track put on it by
  hand since, one taken off for it, is on neither that list nor in the library.

**Measured cost.** Each driven on the branch over a stand in for the provider. New1 taken off its
playlist and put on Deep Cuts, Deep Cuts' old list served: `sync removed` offered its row for removal,
and kept it, naming Deep Cuts, once the list caught up. A set of four with its last track swapped by
hand for one the library lacks, the old four served: `organize` planned to file it as taken, and
listed it as waiting for that track once caught up. Asking costs a request for each other synced
playlist on every run that finds a removal, hundreds on a large account, and one for each set proven.
The provider serving this state was never seen live.

**Closes when:** each is asked where the claim is about to be used: the other playlists only once a row
would be offered, and the set only once it is proven. It earns an issue because a
collection row can go at a gate that says no other synced playlist holds it.
