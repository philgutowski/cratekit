---
title: A custom playlist twin whose Tidal playlist was renamed before a sync that ran without U1238 keeps its old name until it is given the new one by hand
found: building U1238, #2023, 2026-12-29.
issue: no
---

**The mechanism.** A pair keeps the account's name as its last sync read it, and every sync before U1238 replaced it without renaming the twin. Such a twin carries neither the recorded name nor the account's, which is exactly how a twin a person renamed looks, and no record says which it was. The rule is that a person's name stands and nothing is renamed where it is not known who did it, so the twin keeps its name and `sync-pair-name-kept` says so once. An older database put back over a renamed twin reads the same, which is a residual of its own, filed beside this one.

**Measured cost.** Driven on fakes in `tests/test_sync_pair_rename.py`: one warning and one name to give by hand in rekordbox for each such twin, and it follows the account from then on. No track, order or pair is touched.

**Closes when:** each such twin the first sync names has been given its name. Ledger only: a name, said once, with the way out in the warning.
