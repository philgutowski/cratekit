---
title: An old list as long as its count still vouches for a debris playlist's tracks, lets the mirror retire an INBOX batch, and has `sync removed` offer a track a person did not take off
found: while building R-2991, #1807, 2026-12-23.
issue: yes
---

**The mechanism.** After a change that adds as many tracks as it takes off, the provider can serve the
old list, which reads as whole. R-2991 asks once more where `label heard` or `organize`'s debris step
would remove a playlist on its own list, and where a reader says a person took a track off. Three
places ask nothing. The debris step takes a track as filed from the downloaded playlists of its
label's folder (`_LabelFolders.downloaded` in `src/cratekit/organize/root.py`), and an old list there
can hold a track taken off since; asking costs a request for each of them, read before it is known
whether anything goes. The mirror retires a batch's playlist whose list is what the last run agreed
(`left_behind` in `src/cratekit/modules/outbound/mirror.py`), which an old list is while a person's
swap is not yet served. And `sync removed` reads a synced playlist through
`intake.cli.list_playlist_readable` with no doubt given, so a track put on since the old list reads as
taken off.

**Measured cost.** Read in the code, none driven. In the first the one copy of the track on the
account goes, after a person took the other off by hand; in the second a playlist goes with a track
nobody was shown; in the third a person is offered the removal of a library row for a track still on
the account, behind that verb's own gate. The provider serving this state was never seen live.

**Closes when:** each asks once more from past the start before it relies on the list: the folder's
playlists once every track of a debris copy reads as filed, the batch before it is retired
(`removes`), and `sync removed` where a recorded track is missing (`doubt`).
It earns an issue because a playlist can leave the account with a track nobody was shown.
