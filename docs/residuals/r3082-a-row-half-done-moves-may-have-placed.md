---
title: Where Tidal was reordered after a sync pair stopped among its moves and skipped rekordbox, the row of a track Tidal lists with no title or artist that was not moved again stays where rekordbox had it, and once it reads both sides are put in rekordbox's order
found: at the build of R-3082, #1901, 2026-12-25.
issue: no
---

**The mechanism.** A stop that sent moves may itself have put such a track where Tidal lists it, half done, and one reading of the playlist cannot tell that from a person's hand. So after such a stop only a track surely moved since the reading that settled is placed (`pair_plan._since_followed`), and any other stays behind the row before it in rekordbox, as before R-3082. That also holds back a track a person moved before the reading settled, and one that stands where all of the stop's moves, landed, had taken it.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3082: a pair synced as 1, 2, 3, 4; 1 served with no title, rekordbox put to 2, 1, 4, 3 with 5 added last, Tidal put to 1, 4, 3, 2, rekordbox skipped and the sync stopped at its second move. Tidal then put to 4, 3, 2, 5, 1 and read until settled, then to 3, 4, 2, 5, 1. The sync that takes it leaves rekordbox at 3, 4, 2, 1, 5, and with 1 read again the one after puts Tidal there too. No track is lost. It takes a stop among its moves, two reorders on Tidal and at least three syncs between them that wrote nothing.

R-3118 names the same function and is another loss, after a stop that sent no move and that rekordbox's order led.

**Closes when:** the readings kept after such a stop say which tracks a person moved since it, not only since they settled. Ledger only: the card asks that a half done order never reach rekordbox, and this is the side of it that is safe.
