---
title: setbuild --from-sets identifies tracks by artist and title alone, so a remix is its original, and reads the anchor's artist by substring
found: at the review of #1423, U1087, 2026-12-09.
issue: no
---

**The mechanism.** `pairings.track_key` folds artist and title with the version dropped, as the brief's "merged by artist and title" says, so a remix anchor shares its original's record and playlists, and a remix and its original played near an anchor merge into one neighbour under the first version named. The folded key also joins `A` + `B C` and `A B` + `C`. `is_anchor` accepts an entry whose artist contains the anchor's or is contained in it, character by character, so `Vale` reads as `Rowan Vale`. One performance listed on both sources counts as two sets, and two anchors sharing a title make two playlists of the same name.

**Measured cost.** Each driven at the review on hand built sets; none on live tracklists, so how often a live anchor meets one is unmeasured.

**Closes when:** the merge keeps versions apart where a tracklist names two, the artist test compares whole names, a set listed on both sources is counted once, and a playlist name carries the artist when a title is shared.
