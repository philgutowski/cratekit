---
title: a pairing playlist whose move into Pairings failed is never filed there, and the failure names nothing written
found: at the review of #1423, U1087, 2026-12-09.
issue: no
---

**The mechanism.** `from_sets.apply` moves a playlist into the `Pairings` folder only on the run that made it. If the move raises, the playlist is recorded and stays at the account root; a rerun reuses it and never moves it, and `crate organize` may then file it in `Mine`. The raise reaches the person as `internal-error`, naming nothing that was written, where `export set` says what a failed run wrote part way.

**Measured cost.** Driven at the review through the fake account: the rerun placed only the related playlist. The provider refusing a move (`tidal_account.move_to_folder`) was not driven live.

**Closes when:** a reused pairing playlist the record says was made by this verb and that no folder holds is moved on the next run, and a failure part way says what was written.
