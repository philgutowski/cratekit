---
title: A lossless file whose rate mutagen cannot read, an RF64 WAV among them, is held at landing as unread
found: at review round two of #1393, U1077, 2026-12-08.
issue: no
---

**The mechanism.** `export_rates.held_rate` holds a FLAC, WAV, AIFF or ALAC file whose sample rate mutagen cannot read, as the brief says ("a file that cannot be probed ... refuses its landing"). mutagen raises on an RF64 WAV (`ffmpeg -rf64 always`), so such a file is held with "has a sample rate that could not be read" and is not converted.

**Measured cost.** Eight other candidates were driven and none was wrongly held (AIFF-C sowt and fl32, float WAV, six channel WAV, ALAC at 44.1 and 192, FLAC 96, AIFF 24). Whether rekordbox plays or exports RF64 is unmeasured; no source of RF64 in this workflow was found.

**Closes when:** the probe falls back to ffprobe for a file mutagen cannot read, with an RF64 fixture. Ledger only.
