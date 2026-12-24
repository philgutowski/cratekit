---
title: A track whose own add landed and raised on a pair's first sync, taken off in rekordbox before the next one, comes back on both sides
found: round one's review of R-3026, #1842, 2026-12-24.
issue: no
---

**The mechanism.** What the write asked for is kept on a first sync as on any other, but a pair that
has never synced whole has no base, and a first sync only adds (`sync/pair_merge.py`), so it takes off
nothing it is told was. The same holds for any track taken off after a first sync that stopped.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3026. A playlist of three
tracks, its Tidal side made and its add landed and raised, one taken off in rekordbox: the next sync
put it back. Taken off once more after that sync, it stays off.

**Closes when:** it is decided whether a first sync that stopped may take off what it asked for
itself. Ledger only: the rule that a first sync only adds is meant, and the guide says so.
