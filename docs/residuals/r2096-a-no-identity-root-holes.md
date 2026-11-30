---
title: With no volume identity to read, the backup acknowledgment cannot tell another volume, a folder on one, or a hand mount at the library root from the library, and mints over never recorded ages
found: at the review of #1097, R-2096, 2026-11-30.
issue: no
---

**The mechanism.** `core.session_ack.assert_backup_record_reachable` asks
`core.preflight`'s read and write rules, and the write rule's refusal stands
only on the disk the mount folders live on. Where the platform reads no
volume identity (`null_volume_identity`, every platform but macOS and
Windows), the mount state is `identity_unavailable`, readable whenever the
root exists, so three shapes pass both rules: another volume mounted in the
library's slot with a folder at the root; a folder left on another volume
mounted inside the mount folders; and a volume mounted by hand outside the
declared mount folders (`/mnt/NAME`), unmounted, leaving its folder on the
system disk. `preflight.identity_source` names the last as its residual.

**Measured cost.** Driven on Linux with real mounts at review round two:
the terminal rule minted over never recorded ages and wrote
`backup_ack.json` under the folder, and the session rule refused as
`backup-acknowledgment-backup-too-old` saying "run a backup first". Not
produced on a Mac, where the identity setup records is read and each shape
reads `foreign_volume` or `not_mounted` and refuses. On such a platform the
destructive gate refuses `identity_unavailable` whatever the root, so the
acknowledgment minted there is never spent on a write.

**Closes when:** the platform has an identity adapter, or a probe tells a
volume's own folder from one on another disk, which R-2096's brief ruled out.
Ledger only: no DJ on the shipped platform pays.
