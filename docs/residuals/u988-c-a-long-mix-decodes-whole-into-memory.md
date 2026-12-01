---
title: A swipe clip decodes the whole track into memory, and a memory error stops the run rather than passing the file over
found: at the review of #1152, U988, 2026-12-01.
issue: no
---

**The mechanism.** `swipe.clips.decode` reads the whole first audio stream at 11,025 Hz mono and `clip_start` holds several copies (R-2208 records the detector's peak). A `MemoryError` is not a `ClipFailed`, so `cut_all` does not pass the file over and the run stops; a rerun reaches the same file and stops again.

**Measured cost.** Measured by the review: peak 164 MB for a six minute track, 1,409 MB for a one hour mix, linear, so about 4 GB for a three hour recording. Whether a Mac reaches a memory error is not measured; recorded sets are under `Set_Recordings`, rarely rows.

**Closes when:** the decode is bounded (a window, or a lower rate for long files) or a memory error passes the file over. Ledger only.
