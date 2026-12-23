---
title: label prune, export prune and organize's debris plan read a playlist served stale without saying so, so a prune's gate counts a track still there as already off
found: at the build of R-2966, #1783, 2026-12-23.
issue: yes
---

**The mechanism.** `_step` in `src/cratekit/modules/outbound/prune.py`, which `label prune` and
`export prune` plan through, reads `track_names` and `playlist_tracks` and never asks whether the
read is stale, so right after a change a track it should take off and was not served reads as already
off. `downloaded` in `src/cratekit/organize/root.py` reads a label folder's downloaded playlists the
same way, so a debris playlist can be left as holding tracks "in no downloaded playlist" that are in
one.

**Measured cost.** The prune was driven over a playlist declaring 58 and serving 8, two tracks to take
off: the one served was planned to come off and the other, still there, read as already off. Nothing
is lost, since the removal reads the positions again and refuses a stale read before it sends or
records anything. The debris half was read in the code, not driven; that playlist is kept.

R-2788 is the same line said of a track truly withheld, for `export set --prune`.

**Closes when:** both read through `src/cratekit/modules/outbound/whole.py`, the prune naming its own
retry and organize leaving that debris row said as served stale. It earns an issue because a gate
says something false.
