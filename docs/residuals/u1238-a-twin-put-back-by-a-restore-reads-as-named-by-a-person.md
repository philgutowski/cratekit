---
title: After a restore, a playlist copy renamed since that backup is said to have a person's name and never follows its Tidal playlist's name again
found: by the reviewer of #2068, on U1238, #2023, 2026-12-29.
issue: yes
---

**The mechanism.** `crate restore run`, or an older database copied back by hand, gives a custom playlist twin the name it had then, while its pair still records the account's newer name. `pair_rename.decide` reads any name but the recorded one as a person's, so it keeps the old one as `Pair.own_name`. It does not look at `Pair.forgotten`, which says at that very plan that the database was replaced.

**Measured cost.** Driven on fakes: a twin renamed by a sync, its old name put back and `PairStore.forget_rekordbox` run, as a restore does. The next `sync pair` says on the pair's line at its gate that the twin keeps its own name, though Cratekit gave it, and after a second rename on Tidal the twin still has the old one. No track, order or pair is touched. The way back is to give the twin its Tidal name in rekordbox, after which it follows again.

**Closes when:** a twin whose pair says `forgotten` and holds no `own_name` follows its account playlist's name at the next sync, on the gate and rehearsed like any rename, driven after `crate restore run` and after a copy put back by hand. A name a person gave still stands: one kept as `own_name` before the restore, and one typed between the restore and that sync, which the pair can tell only if it also keeps the names Cratekit gave the twin before. An issue: the product says something false, that a person gave the name (METHOD's board bar, b).
