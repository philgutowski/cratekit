---
title: A files fact written before the markers names no archive root, so it lets its mirror vouch for whatever unmarked archive root is configured beside it
found: at the review of #1107, U977, round two, 2026-11-30.
issue: no
---

**The mechanism.** `backup_owner._vouched` reads the archive root a files
fact records under `archive_root`. A fact from before U977 has none, and the
mirror it names vouches for the archive root configured beside it, which is
what lets every library backing up today carry on with no step. A library
with such a fact pointed at another library's unmarked archive root that
holds dated folders claims it, archives into it, and its rotation may purge
the other's folders.

**Measured cost.** Driven at round two with a fact built to predate U977:
the other library's archive gained this library's marker. Reachability
unmeasured: it needs a second library with a pre-U977 fact, and none exists
with one library predating the change. The window closes at each library's
first backup after upgrading, which records the archive root (a skip
included, driven).

**Closes when:** every library has backed up once since U977. Ledger only.
