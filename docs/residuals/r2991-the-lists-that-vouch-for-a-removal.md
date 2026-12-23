---
title: An old list as long as its count still vouches for a debris playlist's tracks, lets the mirror retire or misname an INBOX batch, and has `sync removed` and the set proof say a person took a track off
found: while building R-2991, #1807, 2026-12-23, and at its review.
issue: yes
---

**The mechanism.** After a change that adds as many tracks as it takes off, the provider can serve the
old list, which reads as whole. R-2991 asks once more where `label heard` or `organize`'s debris step
would remove a playlist on its own list, and where `export set`, the set builder and the mirror's edits
say a person took a track off. These still ask nothing:

- The debris step takes a track as filed from the downloaded playlists of its label's folder
  (`_LabelFolders.downloaded` in `src/cratekit/organize/root.py`). Asking costs a request for each of
  them, read before it is known whether anything goes.
- The mirror's read of a batch that left INBOX (`_read_left_behind` in
  `src/cratekit/organize/account_mirror.py`): one whose old list is what the last run agreed is retired,
  and one whose old list is not is said to have been edited by a person.
- `sync removed`, and the set proof (`src/cratekit/export/set_proof.py`), which read through
  `intake.cli.list_playlist_readable` with no doubt given.

**Measured cost.** Each driven at the review over a stand in for the provider. The year playlist lost a
track and the old one was served: the debris copy holding that track was removed. A batch of two with one
track swapped by hand, the old two served: its playlist was removed with the track put on by hand, and
the other way round the step said one track was put in and one taken off, neither made, and told the
person to delete the playlist. `sync removed` offered a track still on its playlist. The set proof said a
track was taken off the playlist since it was made, and `export archive` recorded the set as taken though
the library lacks that track. The provider serving this state was never seen live.

**Closes when:** each asks once more from past the start before it relies on the list: the folder's
playlists once every track of a debris copy reads as filed; the batch with `leaving` its agreed tracks
and `removes` where every track listed is agreed, from `account_mirror.py` alone; and the last two where
a recorded track is missing, for which `list_playlist_readable` must read `doubt` without `current`,
which it does not today. It earns an issue because a playlist can leave the account with a track nobody
was shown.

R-2944 names the same reader, for a listing that failed and then answered, and is another finding.
