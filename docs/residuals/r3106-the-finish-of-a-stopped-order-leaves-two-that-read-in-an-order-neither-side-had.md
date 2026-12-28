---
title: Where a sync pair finishes a stopped order beside a track Tidal lists with no title or artist, two tracks that read can end in an order neither side had them in, and nothing names them
found: at the merge of R-3106, #1921, driving the finish of a stopped order beside it on main, 2026-12-28.
issue: no
---

**The mechanism.** Not traced. The stopped order is finished as it was owed, and a track the stopped sync was adding is placed by that order, though a person has moved others since and both sides have the track elsewhere.

**Measured cost.** Driven on fakes, the same on `main` and with R-3106, in five of 1,177 histories: 3 and 4 served with no title, rekordbox 3, 1, 2, 4 synced, Tidal put to 4, 3, 1, 2, rekordbox to 4, 1, 3, 5, 2 with 5 added, a sync that stopped at that add with rekordbox skipped, then Tidal put to 3, 4, 1, 5, 2. Both sides ended 3, 4, 5, 1, 2, where both had 1 ahead of 5. No track is lost.

**Closes when:** a finish leaves no two tracks in an order neither side had, or names them. Ledger only, by the board bar: it needs a stopped sync, and no track is lost.
