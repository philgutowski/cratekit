---
title: A band move takes a track out of with vox where its genre folder holds two playlists of that name
found: at the review of #2073, R-3325, 2026-12-29.
issue: no
---

**The mechanism.** The places kept are looked up by folder and playlist name,
and the tree's reading leaves out a name two playlists share. What the track
holds is read by playlist, so the one it sits in reads as a place to leave.

**Measured cost.** Driven by the reviewer through `tag energy`, with a vocal
calibration and without: a track in one of two `with vox` under Deep House, set
to Low, ends in neither. The gate lists the playlist it leaves and a restore
puts it back. A fixture made the pair; whether rekordbox lets a person make one
was not driven.

**Closes when:** the kept places are matched by each held playlist's own folder
and name, on both paths, with a test. Ledger only: the input is unmeasured.
