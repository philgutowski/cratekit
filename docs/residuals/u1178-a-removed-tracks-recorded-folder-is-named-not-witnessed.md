---
title: A sync removed rehearsal names a removed track's folder it cannot find instead of resolving its recorded spelling
found: at the build of #1681, U1178, 2026-12-22.
issue: no
---

**The mechanism.** The rehearsal witnesses the parent folder of each frozen
row's file as the plan records it. A file recorded under a spelling not
mounted here is listed under `folders not found` on the rehearsal's facts
rather than resolved through `locations.resolve_recorded_path`, so that
folder is not witnessed.

**Measured cost.** Not driven on a real volume. The removal writes no music
file, so the witness is a second check; the live database and library state
are witnessed on every path.

**Closes when:** the folders are resolved as the deletion pass resolves
them. Ledger only.
