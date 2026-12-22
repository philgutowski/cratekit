---
title: An equal rehearsal binds neither the memberships an adoption finds already filed nor the folders and playlists a filing makes
found: at review round two of #1696, U1194, 2026-12-22, driven, its inputs made by fixture code.
issue: no
---

**The mechanism.** `rehearsed.digest` in `src/cratekit/organize/rehearsed.py`
binds organize's adoption to its plan and its numbering gaps, as `adopt
apply`'s own rehearsal key does, and not to which placements are already held.
`read` in `src/cratekit/write/filing.py` says `a new membership` whether or not
the playlist is there, so a folder or playlist deleted after a rehearsal is
made live by a write the copy never made.

**Measured cost.** Two placements held at the rehearsal and deleted after it
were both written live under `equal`, and one folder and one more playlist
than the copy made were created under `equal` by `route inbox`. Both are adds
the plan names; no membership was wrong. No verb or rekordbox action was driven
as the producer of either state.

**Closes when:** both keys carry each placement as held or new and each folder
and playlist as there or made. Ledger only.
