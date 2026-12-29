---
title: A track Tidal withdrew and offers again without listing it, that no sync recorded as off, takes the row put in for another off its rekordbox playlist, as it does one never replaced
found: at the review of R-3195, #1994, 2026-12-29.
issue: no
---

**The mechanism.** One cause: nothing written says Tidal had the track off before it offered it again, so it stands as one a person took off does and the row goes (`pair_plan._service_edits`, `_stood_for`). A snapshot says it only at a sync of both sides, and the pair's record of rows (`PairStore.saw_rows`, in `pair_write.apply_pair`) only at a sync that gets as far as writing the pair.

**Measured cost.** 9 is put in for 4, both of one recording, and synced. Tidal withdraws the track and later offers it again, not listed. 9 leaves the rekordbox playlist, no file or collection row touched, where `main` before this card put the track back on Tidal. Each way was driven on fakes through `sync pair`, and a row never replaced ends the same on `main` in each, which is R-3095's end:
- withdrawn and offered again between two syncs;
- both sides answered `skip` at each sync while it was off;
- Tidal's list served short at that sync, and nothing else to write;
- a sync stopped, the track withdrawn after, and the run continued and refused as `decision-stale`.

A sync that skipped one side and wrote the other keeps 9, seen withdrawn or not, unless it can say a person took the track off. Whether Tidal ever offers a withdrawn track again is NOT MEASURED.

**Closes when:** a sync that finds a pair's track off Tidal writes that down though it writes nothing else to the pair, driven through `sync pair` for a row put in and one never replaced, with R-3095. Between two syncs nothing can tell. Ledger only: it needs Tidal to offer again a track it withdrew, and the row can be put back. `test_one_withdrawn_and_offered_again_that_no_sync_recorded_is_as_one_never_replaced` holds the first three.
