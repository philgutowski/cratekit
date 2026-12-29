---
title: Where a sync pair rekordbox's order led stops before its first move on Tidal and a person then moves on Tidal the row standing just before a track Tidal lists with no title or artist, the unread track follows that row on rekordbox's side
found: at the review of the merge of R-3131, #1954, 2026-12-29.
issue: no
---

**The mechanism.** That stop owed rekordbox no order, so the next sync keeps the unread track where rekordbox has it, behind the row just before it, and Tidal's order takes the row away with the track behind. R-3131 puts an added row just before the track on both sides, so a history can stand there where before it had the row behind the track on Tidal.

**Measured cost.** Driven on fakes through `sync pair`, the same without R-3131 from the same start: a pair synced as 3, 6, 4, 5, 1, 2 with 1 and 2 served with no title; 6 put last in rekordbox, a sync that stops before its first move, 5 put to the head on Tidal and a sync: rekordbox ends 5, 1, 2, 3, 6, 4 and Tidal 5, 3, 6, 4, 1, 2, where both end 5, 3, 6, 4, 1, 2 with every track read. Of 300 new random histories with an unread track 1 ends right only without R-3131, by this, and 27 only with it. No track is lost.

**Closes when:** a row moved on Tidal after such a stop takes no unread track along in rekordbox, driven through `sync pair`. Ledger only, by the board bar: it needs a stopped sync and a track with no title before it, and no track, row or file is lost.
