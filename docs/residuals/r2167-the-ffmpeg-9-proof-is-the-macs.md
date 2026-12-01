---
title: crate master's FLAC block size fix is proven on ffmpeg 6.1 only, and the cloud cannot run a downloaded ffmpeg 9
found: at the build of #1167, R-2167, 2026-12-01.
issue: no
---

**The mechanism.** The frames loudnorm hands the FLAC encoder were measured on
ffmpeg 6.1 and match both sizes ffmpeg 9.0.2 refused, and the chain and the
encoder now state the block size. Whether 9.0.2 honours `-frame_size` or opens
the encoder from the first frame regardless is not read: either holds, since
`asetnsamples` makes that first frame the block, but neither was driven on 9.
An ffmpeg 9.0.2 was reachable from the container (conda-forge), and running
the downloaded binary was refused by the session's permission gate, as it was
for U983.

**Measured cost.** None yet; a refusal on the Mac names its cause through
U983's excerpt.

**Closes when:** the standing macOS battery on ffmpeg 9.0.2 reads every
mastering test in `tests/modules/test_tools.py` green. Ledger only: the
battery is owed by `main` and settles it with no card.
