---
title: export set, the set builder and label playlists read a playlist's tracks without asking whether the read is stale, so right after a change export set says a person took off tracks that are still there
found: at the review of R-2939, #1770, 2026-12-23.
issue: yes
---

**The mechanism.** The adapter's `playlist_tracks` compares nothing with the declared count, so a
playlist served from before a recent change reads as holding fewer tracks. `export set`
(`src/cratekit/modules/outbound/sets.py`) and the set builder
(`src/cratekit/setbuilder/from_sets.py`) call a track they added and do not see there one a person
took off. `label playlists` (a year or a dated playlist), a collection export and an INBOX batch
plan their adds from the same read. `label heard` read the same way and removed a dated playlist
with tracks it had not seen; R-2939 fixed that one, since it lost tracks. `organize`'s root step
checks a debris playlist against the declared count when it plans, and its recheck before the
removal (`_still_planned` in `src/cratekit/organize/root.py`) does not, so a track put on it between
the gate and the removal is missed when that read is stale.

**Measured cost.** `export set` driven by the reviewer over a stale read: it reported tracks taken
off that were on the playlist, and wrote nothing wrong. The others are read in the code: a track
not served can be sent again, and the client asks the provider to skip one it holds.

**Closes when:** each reads through a listing that says it is stale, as `label heard` does
(`_whole` in `src/cratekit/label/heard.py`), and refuses naming its own retry.
