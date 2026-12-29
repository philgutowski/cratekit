---
title: restore bare-metal recovers the playlist pairs newer than the database beside them and clears none
found: at the review of #2002, U1220, 2026-12-29.
issue: yes
---

**The mechanism.** The mirror carries the pairs record and the database comes from a snapshot of its own day. `restore bare-metal` lets go of nothing, so the first `sync pair` on the replacement drive reads the pairs against an older database. The count each pair keeps since U1220 tells it, unless the pair was not synced since or the database has counted past it.

**Measured cost.** Driven in the review with no count kept: the next sync took a track off the account. With a count the volume guard refused the sync first, so the state after a real setup on a new drive is not measured.

**Closes when:** the recovery lets go of the rekordbox side of the pairs it laid down on the new drive. Earns an issue, since a track can leave the account, though one sync after U1220 gives each pair the count that tells it.
