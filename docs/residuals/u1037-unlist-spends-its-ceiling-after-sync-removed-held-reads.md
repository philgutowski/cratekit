---
title: swipe unlist spent its full call ceiling minutes after sync removed held every synced playlist's read, though U1037's held reads were to make it cheap
found: at attended sitting 115, 2026-12-02, the account tail after the sync pass.
issue: no
---

**The mechanism.** Since U1037, `swipe unlist` answers a synced playlist from the reads `sync removed` holds (`cratekit.sync.removed_kept`, a playlist listed unchanged since it was read whole) and reads only the rest. At sitting 115, `sync removed` ran twice: run `2026-12-02T14:05:42Z-076a46b857691301` stopped at the 1500 call ceiling with 420 reads held, and run `2026-12-02T14:08:50Z-b6d9da2bd9f11bc1` finished, 731 playlists read, 420 of them from the held reads, in 1063 calls. Two minutes later `swipe unlist`, run `2026-12-02T14:11:15Z-be5df4317607b9c4`, spent all 1500 calls and stopped before its gate. Why it did not answer from the reads just held is not measured: the account's listing being read again in full, a playlist's listing changed by the marks and file runs between them, or the held reads not matching unlist's keys are each possible.

**Measured cost.** 1500 calls for no plan, and the account then at 4492 of 4500 calls in the hour, so the rerun, its gate and `swipe unheart` waited until 15:08Z.

**Closes when:** `swipe unlist` run straight after a finished `sync removed` reads its synced playlists from the held reads and spends a small share of the ceiling, measured at a sitting, or the cause is found and recorded. Ledger only until a second run shows it again.
