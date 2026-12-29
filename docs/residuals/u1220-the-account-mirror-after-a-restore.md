---
title: After a restore the account mirror reads a carried account edit as taken out of the library
found: at the build of #2002, U1220, 2026-12-29.
issue: no
---

**The mechanism.** The outbound ledger survives a restore, and each mirrored playlist in it keeps the tracks both sides last agreed on. An edit made on the account and carried into the library since the backup is in that list and on the account, and not in the restored database, so the mirror reads it as a removal made in rekordbox and plans it off. The state inventory answers `kept` for the ledger and says so.

**Measured cost.** Not driven, read from `modules/outbound/mirror_edits.py`'s own rules. The playlist is Cratekit's own copy of the library's, and the mirror's gate names each track before it goes, so what is lost is the account edit, which the restore undid in the library too.

**Closes when:** a restore lets go of what each mirrored playlist agreed on, as it does of the playlist pairs, or a decision that a mirror follows the restored library is written down. Ledger only.
