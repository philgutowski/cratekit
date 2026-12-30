---
title: After a restore, a twin given by hand the name the last sync left it with takes its Tidal playlist's newer name
found: at round one of the review of R-3336, #2084, 2026-12-30.
issue: no
---

**The mechanism.** `pair_rename.decide` reads a twin that carries the name its pair last recorded as following the account, which is also how a person has it follow again (U1238). After an older database is put back the twin carries another name, so that name on it was typed, and where that was before the first sync after the restore and the Tidal playlist was renamed since, the two are not told apart. From that first sync on the name stands. The same with no restore, where a person renames the twin and then gives it that name back between two syncs.

**Measured cost.** Driven on fakes, the same before R-3336: a twin last recorded as `Mia Dawn`, an older copy put back, the Tidal playlist renamed `Mia Late`, `Mia Dawn` typed on the twin, and the next sync renamed it. The gate lists the rename before anything is written, and no track is touched.

**Closes when:** Phillip says a name typed that is the last one Tidal gave should stand, and the row's state (`Pair.given`) is read for it. Ledger only: it takes exactly that one name, and giving it is the documented way to have a twin follow.
