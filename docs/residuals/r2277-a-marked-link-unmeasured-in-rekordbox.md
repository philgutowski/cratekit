---
title: Whether rekordbox reads a My Tag link marked removed as taken off is unmeasured, and mytags-vocals now tags such a row again
found: at the build of #1196, R-2277, 2026-12-01.
issue: no
---

**The mechanism.** A No vocals answer on a tagged track takes the vocal My Tags off by setting `rb_local_deleted` on each `djmdSongMyTag` link and keeping the row (`rb_nodes.remove_my_tags`, through the guard's `untags` admission). Every Cratekit reader (`write/vox_tag.py`) reads a marked link as no tag, so routing follows it. Whether rekordbox's own My Tag view and its export read the marker the same way, and whether rekordbox marks a link it takes off by hand or deletes it, was not measured: the container has no rekordbox. Since `add_my_tag` now reads the marker as the reader does (the mechanism of R-2063), `metadata mytags-vocals --apply` tags a row again whose link reads marked removed, unless a hand No stands for it; on base it reported that link `already`.

**Measured cost.** None driven. If rekordbox ignores the marker, a track a No took `vox` off still shows `vox` in rekordbox while Cratekit files it outside `with vox`. If rekordbox marks a link a person takes off by hand, `mytags-vocals --apply` puts the tag back when the file's score clears the cut and no hand No stands.

**Closes when:** the first real phone sync (#1162) reads, on a throwaway track, what rekordbox shows after a No took its `vox` off, and a My Tag taken off by hand in rekordbox is read back from the copy. Ledger only: it closes at an attended sitting.
