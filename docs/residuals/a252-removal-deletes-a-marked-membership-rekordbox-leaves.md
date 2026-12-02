---
title: remove_from_collection deletes a membership already marked removed, which rekordbox's own Remove from Collection leaves in place
found: at attended sitting 115, 2026-12-02, A252 (#1275).
issue: no
---

**The mechanism.** `rb_removal.remove_from_collection` deletes every `djmdSongPlaylist` row naming the removed content ID, marked `rb_local_deleted` or not. A252 measured rekordbox 7.2.20's Remove from Collection on a throwaway that held four live memberships and one already marked removed (TrackNo 0, in INBOX / Analyze, marked by an earlier visit): rekordbox deleted the four and left the marked one unchanged in every column, naming no content row afterwards.

**Measured cost.** One extra delete of a row that names nothing afterwards either way. Nothing differs in rekordbox's view, and the read back passes; it is a difference from rekordbox's shape, not a fault a person sees.

**Closes when:** the removal leaves a marked membership in place as rekordbox does, or the solutions entry `rekordbox-remove-from-collection-deletes-my-tag-links-outright.md` says why this product keeps deleting it. Ledger only: harmless either way.
