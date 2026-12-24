---
title: A track put back on Tidal exactly where a stopped sync's move, sent and never landed, would have left it still leads once it reads
found: at the review of R-3049, #1865, 2026-12-24.
issue: no
---

**The mechanism.** A stopped write whose last move was sent and never read back may or may not have landed it (`StoppedWrite.ways` holds both orders). Tidal standing in the order that move would have left reads as the write's own doing, so a track known moved before the stop is still moved. A person who put it back by hand to that same order looks the same.

**Measured cost.** Driven on fakes through `sync pair` by the review: the stopped order is finished and an order made in rekordbox since is undone, where before R-3049 it led. It needs the move not to have landed and the person to have made the same change by hand. No track is lost.

**Closes when:** never by what Tidal lists, since the two histories leave the same listing. Not an issue: rare, and the order is one move to put right.
