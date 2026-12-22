---
title: inbox rotate ages a split's playlists from the day of the split, not the day the batch landed
found: at the review of #1664, U1171, 2026-12-22.
issue: no
---

**The mechanism.** `rotate.landings` ages each playlist identifier by the `started` time of the earliest record naming it. A split's playlists are first named by the split's own record, and an adopted playlist is named first there too, so a batch split weeks after it landed rotates into Archive that much later than a pass batch of the same day.

**Measured cost.** Not driven, since it needs the clock moved across the rotation's window. A split playlist sits in INBOX longer than its landing would have kept it; nothing is lost.

**Closes when:** the split records the batch's landing day beside each entry and rotate ages by it. Ledger only.
