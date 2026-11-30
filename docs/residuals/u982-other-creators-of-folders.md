---
title: Folders made by a raw recursive mkdir are not asked whether their drive is away
found: at the review of #1119, U982, 2026-11-30.
issue: yes
---

**The mechanism.** U982 guards `config.mkdir_private` and the night pass. The
review counted 28 sites that make folders with a raw recursive `mkdir` or
`os.makedirs` and do not pass through `mkdir_private`, and 35 handlers that
catch only `OSError`. A path under the mount slot of a drive that is away,
reached through one of those sites, is answered by the operating system:
`EACCES` under a root owned `/Volumes`, read as `path-permission-denied` with
Full Disk Access advice, or, run as a user who may write the mount folder, a
folder made on the boot disk where the drive mounts.

**Measured cost.** The review ran 131 verbs bare with the library drive away,
base against head: no traceback, no internal error, none naming Full Disk
Access on the branch (seven on the base, each now the new cause).
`export collection` to an absent slot answers `path-permission-denied` in its
own words on both. Which of the 28 a person reaches with a drive away was not
driven one by one.

**Closes when:** every site that makes a folder outside `mkdir_private` either
goes through it or asks `config.refuse_unless_mounted` first, and a battery
test finds a recursive `mkdir` outside the two, as `tests/test_config.py`
finds a mode setting one today. It earns an issue under the board bar's (d):
the guard on a path that writes is absent there.
