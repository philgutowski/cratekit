---
title: `sync removed` takes another synced playlist's old list as lacking a track that is on it, and the set proof and a batch that left INBOX an old list that lacks nothing recorded
found: while building R-2998, #1817, and at its review, 2026-12-23.
issue: yes
---

**The mechanism.** R-2998 asks once more where a recorded track is missing. Three claims rest on a
list where none is, and ask nothing:

- "On no other synced playlist" is read off every other one. A track taken off its downloaded
  playlist and put on another, one taken off that other in the same while, is missing from the
  other's old list, which is as long as its count, and nothing recorded says it should be there.
- A set whose recorded tracks are all on the old list is filed as taken though a track put on it by
  hand since, one taken off for it, is on neither that list nor in the library.
- A batch that left INBOX whose old list holds every agreed track and one more is said to have had that
  one put in it (`_read_left_behind` in `src/cratekit/organize/account_mirror.py`).

**Measured cost.** Each driven on the branch over a stand in for the provider. New1 taken off its
playlist and put on Deep Cuts, Deep Cuts' old list served: `sync removed` offered its row for removal,
and kept it, naming Deep Cuts, once the list caught up. A set of four with its last track swapped by
hand for one the library lacks, the old four served: `organize` planned to file it as taken, and
listed it as waiting for that track once caught up. A batch agreed on two, holding a third put on by
hand and swapped since for another, was said to hold the one no longer there, and the person told to
make that change in rekordbox and delete the playlist, which holds the other. Asking costs a request for each other synced
playlist on every run that finds a removal, hundreds on a large account, and one for each set proven or batch edited.
The provider serving this state was never seen live.

**Closes when:** each is asked where the claim is about to be used: the other playlists only once a row
would be offered, the set only once it is proven, and the batch wherever a snapshot says what was agreed on it. It earns an issue because a
collection row can go at a gate that says no other synced playlist holds it.
