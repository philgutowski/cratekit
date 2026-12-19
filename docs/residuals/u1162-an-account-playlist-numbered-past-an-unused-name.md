---
title: An account playlist titled as the batch's source is numbered past the batch's name without hearts even when that name is not used
found: at the review of #1637, U1162, 2026-12-19.
issue: no
---

**The mechanism.** To keep a batch and an account playlist of one landing from sharing a name (round one's finding), `land_native._native_split` numbers the account playlists past both names the batch may take, its first and the one without the hearts' word, since which it keeps is decided later in `native_plan.plan_rows`. When the batch keeps its first name, or makes no playlist at all, an account playlist titled exactly as the source words (`Tidal playlists`) still lands as `Tidal playlists oct 26 2` with no `Tidal playlists oct 26` beside it. Separately, the write's check of a name chosen free for the batch runs even when the plan makes no batch playlist, so a landing that took that name in between refuses `decision-stale` needlessly.

**Measured cost.** Driven by the review on fixtures: a number in one playlist's name, carried to the account by the mirror; nothing lost or merged. The needless refusal needs two landings at once and was not driven.

**Closes when:** `plan_rows` decides the batch's name before the account playlists are numbered, and the free check asks only a plan that makes the batch playlist. Ledger only.
