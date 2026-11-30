---
title: A leftover mount slot is read through R-2096's exception, whose answer on a Mac's firmlinked mount folder is unmeasured
found: at the review of #1119, U982, 2026-11-30.
issue: no
---

**The mechanism.** `preflight.away_slot` refuses an absent slot always, and a
slot that is there but holds no volume only when the path's containing mount
is above every mount folder, the exception R-2096 drew for a volume mounted
at the mount folder itself (`session_ack._on_a_volume_in_the_mount_folders`).
On macOS `/Volumes` is a firmlink into the data volume, so
`os.path.ismount('/Volumes')` may answer True there; if it does, the
containing mount of every path under `/Volumes` is `/Volumes` itself and a
leftover `/Volumes/<name>` folder is never refused, by `mkdir_private` or by
the night pass, as it is never refused by R-2096's acknowledgment rule today.

**Measured cost.** On Linux with a tmpfs at the mount folder the review
drove it: a leftover slot was made into while `identity_source` answered
None for the same path. On a Mac it was not driven. macOS removes a slot when
a drive unmounts, which is the case the card measured (five nights, each an
absent slot), and an absent slot is refused there in every case.

**Closes when:** a sitting reads `os.path.ismount('/Volumes')` on the Mac; if
it is True, the exception asks a device or volume identity instead of the
containing mount, in `preflight` and in `session_ack` both.
