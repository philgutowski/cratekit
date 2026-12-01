---
title: Four guards of U1024's band move kill no test, each behind a second layer that holds alone
found: at the mutation table and review round two of #1243, U1024, 2026-12-01.
issue: no
---

**The mechanism.** (1) `energies.band_place`'s `if not split` (row M06): with it removed, the loop over levels finds no sub whose id is a band in a bucket with no split, and returns None anyway. (2) `mirror_edits.plan_band_moves`' `target[0] != truth.genre` (row M12): `target_tags` tries the file's own genre first, so it returns another word only for a genre no level of which files into the band. (3) The band branch of `mirror_edits._write_tags` reading the level back: the mark's read back fails alongside it on every file driven. (4) `analysis.cli.handle_restamp` failing a file whose mark cannot be read: with the step removed, the file is measured and its write fails with the same cause. Review round two also showed the band branch's keeping of a second Vorbis GENRE value has no test, driven correct today with a two valued FLAC.

**Measured cost.** None driven: in each case the outer layer held on every input tried, and the inputs that would separate them (a genre whose bucket splits yet no level reaches the band, a file whose tags fail to read but still write) were not produced. At the 25 row cap no composite pass was run.

**Closes when:** a test drives each separating input, or the redundant layer is removed. Ledger only.
