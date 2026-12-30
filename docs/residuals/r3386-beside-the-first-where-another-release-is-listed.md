---
title: A second file of a recording added after its track was taken off Tidal is taken out past a sync that skipped Tidal, where another release of the recording is still listed there
found: at the review of R-3387, #2107, 2026-12-30.
issue: no
---

**The mechanism.** `pair_write._keep_rows_seen` names no row beside a track a person took off, but the other release, listed still and of the same ISRC, names each file of the recording as its own (`PairPlan.rows_for`). The next plan reads the added file as standing before the track went.

**Measured cost.** Driven on fakes through `sync pair`, the same before R-3387: a pair synced as 1, 2, 3, 4, 6, where `t3` and `t6` are two releases of one recording; `t3` taken off Tidal; 9, of that recording, added beside 3; a sync that skipped Tidal. The next whole sync takes 9 out, and both playlists hold the recording by 6 and `t6`. Put in for 3 rather than beside it, 9 stays. `test_but_one_added_beside_the_first_there_goes_as_it_did` pins it.

**Closes when:** a file is named beside the release it stands for alone. Hiding it from the listed release too was built and taken out: over 380 random histories against the base it brought back five tracks a person had taken off last, one of them past a sync that saw the file, and by a script of its own took a track off both sides with another file of it left. Ledger only: a skipped sync has to come between, and the recording stays on both sides.
