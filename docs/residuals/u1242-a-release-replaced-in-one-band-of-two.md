---
title: A release the service replaces in one genre band while another band still lists the old one is carried as a move
found: at the review of #2027, U1242, 2026-12-29.
issue: no
---

**The mechanism.** `mirror_swaps.find` tells no swap while the old release is still listed on any mirrored playlist, since the service replaces a release everywhere. A track that sits in two bands of the genre tree, its old release gone from one and still on the other, is then a removal from the first alone, which the edit rule reads as a move to the band it is left in. `mirror_edits.REMOVALS` holds no move, so nobody is asked who took it off, and the new release is read as an addition of its own.

**Measured cost.** Driven on the fixtures at the review: a track in Deep House Low and Med, replaced on Low alone, was planned out of Low and left in Med, and its new release was queued for download. Nothing is known to make the state: the service has not been seen to replace a release on one playlist and not on another. A listing served from before the change is held by its own rule.

**Closes when:** a move that only takes a track off is asked about as a removal is, or a swap on the account is seen to do this and is told. Ledger only.
