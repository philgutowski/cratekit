---
title: intake land --jobs refuses an intake tree on the xml bridge
found: at the build of #1664, U1171, 2026-12-22.
issue: no
---

**The mechanism.** `land_cli._intake_land` refuses `--jobs` when the intake tree is not database native, since a bridge landing writes no database and its playlists are an XML file's. `inbox split` reads and writes the database alone.

**Measured cost.** None on Phillip's library, whose intake tree is native. A bridge library lands hand jobs as one batch, as before.

**Closes when:** a bridge library needs it, by the bridge writing one playlist per claim as a pass's bridge landing does. Ledger only.
