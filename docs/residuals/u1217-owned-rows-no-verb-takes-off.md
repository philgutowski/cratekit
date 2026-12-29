---
title: No verb takes back an owned track a landing added to a joined INBOX playlist
found: at the review of #1999, U1217, 2026-12-29.
issue: no
---

**The mechanism.** A landing that joins an INBOX playlist adds the tracks it brought and any newly listed track the library already held, and its record tells the two apart (`added` and `owned`). `crate intake unland` takes rows out of the collection, so it undoes the first kind only: given an `owned` row it would remove a track another landing brought. Nothing removes one membership.

**Measured cost.** Undoing such a landing leaves the owned tracks in the INBOX playlist, to take off in rekordbox by hand.

**Closes when:** an undo reads the landing's record and takes its `owned` rows off the playlist alone. Ledger only.
