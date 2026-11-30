---
title: --snapshot-volume names the identity both the snapshot and the mirror of a restore are held to, so naming another library's mirror also names its snapshot
found: at the build of #1107, U977, 2026-11-30.
issue: no
---

**The mechanism.** `crate restore run --include-mirror` and `crate restore
bare-metal` refuse a mirror marked for another library unless
`--snapshot-volume` names it (`backup_owner.assert_mirror_restorable`). The
same flag is the identity the snapshot is held to, so a person cannot pull
library A's database with library B's mirror in one restore. That is the
conservative pairing: a recovery mixing two libraries is not a case the brief
asks for, and the flag was already the one place a person names an identity.

**Measured cost.** None driven; a mixed restore takes two restores.

**Closes when:** a person asks for a mixed restore; ledger only.
