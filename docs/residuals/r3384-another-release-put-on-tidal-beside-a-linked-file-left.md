---
title: Where the file left by a track taken off Tidal is the one its link names, another release of the recording a person puts on Tidal brings the first release back beside it
found: at the review of R-3384, #2106, 2026-12-30.
issue: no
---

**The mechanism.** A file left is read with no track until the account lists the recording again (`pair_plan._left_alone`). Another release does so by its ISRC, and the file is then matched as ever, by its link first, which still names the release the person took off. So both are asked of Tidal.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3384: a pair synced as 1, 2, 3, 4; 9, of 3's recording, put ahead of 3 and synced; `t3` taken off Tidal, and two syncs; another release of the recording put on Tidal by hand. The next sync puts `t3` on Tidal beside it. The gate shows the addition, and taken off once more it stays off. Where the file left is not the one the link names, the other release alone stands.

**Closes when:** a file left whose link names a release off the account is matched by its ISRC first. Ledger only: a second release is added once, shown at the gate, and no track or file is lost.
