---
title: An unrecorded set copy in the account's Exports folder is told by its name alone, and its namesake check reads plain playlists only
found: at the review of #1479, U1110, 2026-12-11.
issue: no
---

**The mechanism.** `crate playlist redate --account` renames a set's old form name in the Exports folder that the export ledger does not record when its set in rekordbox carries the new name (`_export_item` in `intake/redate.py`). Nothing says which library playlist it was exported from, so it is held only while a playlist outside the landing folders still carries the old name (`stays`). That read is `_found`, which keeps plain playlists alone, so a smart playlist outside the landing folders carrying the old name does not hold it. A recorded copy is decided by its record's library path instead (round two) and is not affected.

**Measured cost.** Not driven: whether an export of a smart playlist leaves an unrecorded copy in Exports is unmeasured; 0 candidates were driven. At worst a copy exported from a person's own namesake playlist, before the ledger recorded exports, takes the set's new name.

**Closes when:** the namesake check reads every playlist kind outside the landing folders, or an unrecorded copy is held whenever any namesake stands. Ledger only.
