---
title: With no vocal calibration on the machine, a band set by hand also takes the track out of its folder's with vox playlist
found: at the review of #2029, U1244, 2026-12-29.
issue: yes
---

**The mechanism.** `mirror_edits._refile` derives where a track belongs with
the vocal threshold it is given. With no calibration file that is None, the
derivation places nothing in `with vox`, and the playlist the track is held in
reads as one routing does not file it into, so it is left. Beside a threshold
the same track keeps it. The function was there before this unit, and the
phone's band answers write by it too.

**Measured cost.** Driven on a fixture library by the reviewer: a track in Deep
House / High and `with vox`, no calibration file, set to Low by `tag energy`,
left both. The gate lists the playlist among those it leaves and a restore puts
it back, but a phone's answer applied at a sync has nobody reading it, and
`converge` then reports the tree matching with vocals not compared. The
membership was placed by the fixture; its likely source is a drag by hand or a
calibration file lost with a machine.

**Closes when:** `_refile` leaves a held vocal place alone where the threshold
is None, as `untagged` does for a library with no vox tag, with a test through
`tag energy` and one through a phone's answer.

R-2854 names the same function for another reason, the tools folder it does not read.
