---
title: Where two files of one recording stood at the last whole sync and the track is taken off Tidal, a sync that skips Tidal or stops coming first has both files taken out
found: at the review of R-3384, #2106, 2026-12-30.
issue: no
---

**The mechanism.** The sync that skips Tidal takes the first file out and moves no snapshot, so nothing says the other was left (`Pair.files_left` is recorded with the snapshot). The next sync reads that file as the track, which the last whole sync held on both sides and Tidal lacks, and takes it out as it does any one file.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3384: a pair synced as 1, 2, 3, 4; 9, of 3's recording, added beside 3 and synced; `t3` taken off Tidal; a sync that skipped Tidal, or one stopped at an add. The next whole sync takes 9 out, and neither playlist has the track, which the person had taken off Tidal. With a whole sync first, or the stopped run continued, 9 stays. Both files and their rows in the collection stay, and the gate shows the removal.

**Closes when:** a sync that takes the first file out and moves no snapshot says which files it left. Ledger only: a skipped or stopped sync has to come first, both files went with a track the person took off, and one file alone goes so too.
