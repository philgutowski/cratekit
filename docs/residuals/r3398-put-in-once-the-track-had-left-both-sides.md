---
title: A track taken off Tidal comes back at every sync where the file it stands by was put in once the track had already left both sides
found: by the review of R-3398, #2115, 2026-12-30.
issue: yes
---

**The mechanism.** The pair's record begins the rows of a track only at a sync that finds the row its link names in the playlist (`pair_write._matched_now`). Here that row left with the track, while the collection and so the link keep it, and the file put in later is matched by its ISRC. So the record names no row for the track, `pair_plan._stood_for` and `pair_plan._left_of_two` answer nothing, and the file reads as an addition at each sync. R-3316 names the same record for a pair an older version synced and for a database put back; this one needs neither.

**Measured cost.** Driven on fakes through `sync pair`, with whole syncs alone and one release: a pair synced as 1, 2, 3, 4; `t3` taken off Tidal and synced, which takes 3 out; 9, of 3's recording, put in and synced twice, which puts `t3` on Tidal. `t3` is then taken off three times with a sync after each, and is back each time. The same with two releases both taken off first. 9 taken out of rekordbox alone then brings 3 back in its place. All of it is the same without R-3398.

**Closes when:** a track so matched has its file named by the record, or the removal is read without it, so the track taken off Tidal stays off. An issue: ordinary syncs undo what a person removed, each time.
