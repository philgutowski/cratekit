---
title: A row put in rekordbox just behind a track Tidal withdrew and lists again goes ahead of it on both sides after a sync that skipped rekordbox
found: building R-3151, #1977, 2026-12-27.
issue: no
---

**The mechanism.** A row left where rekordbox has it goes behind any track new since the last whole sync that Tidal lists ahead of it, so one put first on Tidal ends first (R-3072). A sync that skips rekordbox puts a row a person added there on Tidal too, ahead of the withdrawn track, which Tidal lists last, and nothing says that place was ours and not a person's.

**Measured cost.** Driven on fakes through `sync pair`, the same on `main`: a pair synced as 1, 2, 3, 4, `t1` withdrawn and synced, back last with no title, one sync with rekordbox skipped, 5 put second in rekordbox, another such sync, then 1 reads: both sides end 5, 1, 2, 3, 4, where rekordbox had 1, 5, 2, 3, 4. With Tidal skipped at the second they end as rekordbox had them. No track is lost. R-3151's rows end so too, where on `main` they ended last, and so where such a sync brought in the row behind it on both sides alike.

**Closes when:** a row a sync of ours put on Tidal keeps the side of the held one that rekordbox has it on, driven through `sync pair`. Ledger only, by Phillip's rule of 2026-12-27: it takes a skipped sync, and no track, row or file can be lost.
