---
title: A track under seventy five seconds with no breakdown is labelled loudest though its clip starts at thirty percent without any loudness compared
found: at the review of #1151, U987, 2026-12-01.
issue: no
---

**The mechanism.** `swipe.clip_start._loudest_start` looks for the loudest thirty seconds lying wholly between thirty and seventy percent of the track. Under seventy five seconds no such window fits, so the start is pinned to thirty percent and no window is compared, yet the answer still names the rule `loudest`.

**Measured cost.** Driven by the review: a seventy second track of forty seconds of breakdown then thirty full gives a start of 21 seconds, missing the loud stretch at 40. Short tracks are rare in a DJ library and the clip still plays inside the track; nothing calls the detector yet.

**Closes when:** a short track either searches every window that fits or reports its own rule, decided once the first attended card hears real clips. Ledger only.
