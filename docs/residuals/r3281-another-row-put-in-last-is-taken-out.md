---
title: Another row of the same recording a person puts in rekordbox after its track was taken off Tidal is taken out, where the same row put in again is kept
found: at the review of R-3281, #2057, 2026-12-29.
issue: yes
---

**The mechanism.** A row a person puts in again is read as theirs by its new membership, and only of a row the snapshot held
(`plan_pair`, `readded`). Another row of that recording is matched to the track, which the snapshot held on both sides, so the track off Tidal
reads as the person's removal and that row's addition is not weighed against it.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3281, with no side skipped and nothing stopped: a pair synced
as 1, 2, 3, 4; `t3` taken off Tidal by a person, row 3 taken out of rekordbox, then 9, of the same recording, put in by hand last. The next
sync takes 9 out, and neither playlist has the track. With row 3 itself put in again the track goes on Tidal and stays. The gate
shows the removal, and the file is left alone. The same where a sync that stopped had put 4 in for 9 and the person puts 9 back, or adds 4 a second time.

**Closes when:** a row put in after the track was taken off Tidal is kept whichever row of the recording it is, driven through `sync pair`, and
one there before that still goes. An issue: a track a person put in leaves both playlists.
