---
title: Liked and Disliked drop a track whose title, artist or file path changes after its answer
found: at the review of #1168, U1003, 2026-12-01.
issue: no
---

**The mechanism.** `marks._live` admits a row only while it is still the track
the phone was shown (`plan._shown`), as every other swipe answer is judged, so
a title edited in rekordbox takes the row out of Liked or Disliked at the next
pass, said on the gate as taken out.

**Measured cost.** Driven at review with a title changed by hand. No Cratekit
verb writes a title, artist or path after landing, so the producer is
rekordbox, not driven.

**Closes when:** a membership is kept for a row whose identity holds by row id
and the change is a tag edit, or the gate says why. Ledger only.
