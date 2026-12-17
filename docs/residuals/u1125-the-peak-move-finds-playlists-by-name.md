---
title: A peak move finds the genre folders and band playlists by their declared names, so a band renamed in rekordbox is not left and a band of the declared name is made beside it
found: at the build of #1542, U1125, 2026-12-17.
issue: no
---

**The mechanism.** `organize.mirror_edits._peak_memberships` reads the tree as `read_tree` does, every playlist by its folder's name and its own, as the account mirror's edits and U1024's band move do. `route resort`, `rebuild` and `adopt apply` instead resolve a destination through the node map a write recorded (`rebuild.resolve_destinations`), so they follow a folder or a band a person renamed in rekordbox. A peak move does not: under a renamed genre folder the row is left whole, named `place-unreachable`; under a renamed band playlist the track is not taken out of it (its name is no band's), and a clear makes a playlist of the band's declared name beside the renamed one. A Peak playlist the move makes is not recorded in the node map either, until the next resort files into it.

**Measured cost.** Not driven: read from the two readers. No fixture renames a band playlist, and whether the live library holds one renamed in rekordbox, rather than labelled in the taxonomy copy, was not read. Where it does, a marked track sits in its renamed band and Peak both, and `converge` would say so.

**Closes when:** the peak move resolves its places through `rebuild.resolve_destinations` with the tree's convergence record, and records the node of a playlist it makes; or an attended read of the live tree shows no band or genre folder is renamed. Ledger only until driven.
