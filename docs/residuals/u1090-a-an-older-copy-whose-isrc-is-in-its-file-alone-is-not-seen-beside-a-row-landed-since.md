---
title: A pair joins a queued track to the one row landed since its job, unaware of an older copy whose ISRC is in its file alone
found: at the review of #1428, U1090, 2026-12-09.
issue: no
---

**The mechanism.** `pair_plan._owned`'s last step (U1090) reads only the rows standing intake landings made since the job holding the track was queued. A library row from before the job that carries the same ISRC in its file alone, with an empty ISRC column and in no INBOX playlist, is read by no step, so one landed row answers alone and joins the twin rather than reading `ambiguous`.

**Measured cost.** Driven with a fixture at review: row 7 predating the job and row 8 landed since, both with the ISRC in the file only, gave `['1', '8']` and no ambiguous warning. No producer was driven: the job's own route runs `intake missing`, which likely calls such a track owned, so a second copy needs a landing run by hand. The cost is a duplicate nobody named, not a lost track.

**Closes when:** the step, or the library's ISRC index, reads file ISRCs of rows outside the landing window for a code it finds once, or a test shows `intake missing` always calls the older copy owned. Ledger only.
