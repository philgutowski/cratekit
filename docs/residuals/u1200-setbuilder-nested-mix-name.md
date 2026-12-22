---
title: The set builder reads a title whose mix name holds brackets of its own as having no version, so it is not matched to the same track spelled plainly
found: while building #1704, U1200, 2026-12-22.
issue: no
---

**The mechanism.** `setbuilder/pairings.py` `split_version` keeps its own pattern, which allows no bracket inside a group, as the matcher's did before U1200. `Tide Line (Orla (Sund) Remix)` answers the whole string and no version. It was left alone because `track_key` is made from that split and `pairing_record` files the playlists already made on the account under it: a changed split would make a second pair of playlists for an anchor of this shape. `loose._FEATURING` has the same limit for a nested credit, and so has `intake/candidates.py` `_GROUP`, which then leaves the guest of a nested credit out of the artists it compares.

**Measured cost.** Read, not driven through a verb. A neighbour with such a name counts apart from its other spellings in the ranking.

**Closes when:** the set builder splits through `acquire/brackets.py` and a record filed under the old key is still found. Ledger only.
