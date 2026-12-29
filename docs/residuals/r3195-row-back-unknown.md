---
title: Where a second row of a track's recording left a paired playlist, lost its ISRC and came back, the row put in for another taken out takes their track off Tidal
found: at the review of R-3195, #1994, 2026-12-29.
issue: no
---

**The mechanism.** The pair names every row read as a track's while it stands in the playlist (`pairs.Pair.matched`), and the next whole sync after a row leaves lets it go. Back with no ISRC to read, it is a row no sync knows for the track's, so the other one is still named alone and its removal is read as the track's (`pair_plan._stood_for`). The residual beside it, `r3195-short-listing.md`, names the same function for the opposite end, a removal not taken.

**Measured cost.** 7 and 9 are rows of 4's recording, 9 put in for 4. In each way the track leaves its playlist on Tidal while 7 still stands in rekordbox, where `main` before this card kept it by putting 4 back. No file and no collection row is touched, only playlist entries. Each was driven on fakes through `sync pair`; for a row never replaced in 9's place `main` ends so:
- **Taken out and put back.** 7 taken out and synced, its file saved again without its tags, put back and synced, then 9 taken out, or the track off Tidal. `main` takes the track off too, driven both ways.
- **An older Cratekit between.** It drops the record, 7 loses its ISRC, 4 is put back beside the two and taken out again, a sync at each, then 9 is taken out. `main` takes the track off too, driven with 7 having lost its ISRC beside a 4 never replaced.
- **A pairs file put back from a backup**, from before 7 was put in, and 7 given another recording's ISRC by hand. `main` takes the track off too, driven both ways. With the ISRC cleared instead nothing comes off.
- **7's `UUID` changed under the same id, its ISRC lost.** What `main` does beside a row never replaced was not driven here. Nothing in `src` rewrites a collection row's `UUID`, and whether rekordbox ever does under one id is NOT MEASURED.

**One more, with one row alone.** Tidal withdraws 4's track and offers it again without listing it, both between two syncs. No sync saw it, so it stands as one a person took off does: 9 leaves the rekordbox playlist, no file or collection row touched, where `main` before this card put the track back on Tidal. For a row never replaced `main` ends the same, driven beside it (`test_one_withdrawn_and_offered_again_before_any_sync_is_as_one_never_replaced`). Seen withdrawn by a sync that skipped a side, 9 stays, which R-3095 has open for a row never replaced. Whether Tidal ever offers a withdrawn track again is NOT MEASURED.

**Closes when:** a row once read as a track's is remembered after it leaves the playlist, and one that comes back holds a removal of the other back, driven through `sync pair`; the last has nothing to tell it by. Ledger only: each of the four needs a row that lost its ISRC and, but for the last, left what the record knew, and a row never replaced ends the same. `test_a_second_row_no_sync_can_know_again_ends_as_beside_one_never_replaced` holds the first and the third.
