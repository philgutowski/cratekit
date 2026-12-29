---
title: Where Tidal is served without a track it lists with no title or artist, at a sync that skips rekordbox and adds a row a person put in rekordbox just before that track, and the person then puts the track before the row on Tidal, the row goes back before it on both sides
found: at the replay after the second review of R-3130, #1953, 2026-12-27.
issue: no
---

**The mechanism.** The skipped sync adds the row last and keeps the track where it guesses it stands (`pairs.OrderLeft.account`), naming it as one it could not place. The row is still last at the next sync, so R-3081's rule (`pair_plan._still_last`) reads it as one nobody moved and puts it before the track, though the listing has the track before the row by the person's own move. What the order says of a track it could not place is not asked.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 3, 1, 4, 2 with 3 served with no title; 6 added in rekordbox before 3, a sync with rekordbox skipped that Tidal serves without 3, then 3 put just before 6 on Tidal and a whole sync: both sides end 1, 4, 2, 6, 3, where they end 1, 4, 2, 3, 6 with every track read. No track is lost.

Neither R-3132, a stop before its first move, nor R-3133, an unread track that reads again: here no sync stopped and the track never reads.

**Closes when:** a row last on Tidal goes before such a track only where the track is not known to have been moved past it there, driven through `sync pair`. Reading the guess as its place was tried at R-3130 and held rows back that nobody had passed. Ledger only, by the board bar: it needs a skipped sync and a track with no title before it, and no track, row or file is lost.
