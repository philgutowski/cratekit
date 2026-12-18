---
title: A set copy in Exports that neither ledger records is still listed as owed its twin
found: at the review of #1564, U1139, 2026-12-17.
issue: no
---

**The mechanism.** `crate sync land`'s owned in full list (`sync_land._owned`) leaves out what `twins_cli.kept` names: a label's, a set's or the mirror's playlist, one `crate export` recorded in the export ledger, and one the set archive's record took. A set copy filed in the account's Exports folder that neither ledger nor the mark record holds (U1110 found such copies) is swept as intake, and once every track is owned it is listed with `sync mark --job` and `sync twins --job`, as before this unit.

**Measured cost.** Not driven against the real account; whether the two set copies sitting 131 listed are recorded is unread from the cloud. If unrecorded, they stay listed, and after three passes are named under `owned_left` with no command.

**Closes when:** the pass reads the Exports folder by `kinds.decide(cfg, kinds.EXPORTS, ...)` and leaves its playlists out, or the copies are recorded in the export ledger. Ledger only.
