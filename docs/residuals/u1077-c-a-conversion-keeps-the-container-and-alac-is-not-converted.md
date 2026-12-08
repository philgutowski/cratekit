---
title: A landing conversion keeps the file's container rather than writing 24 bit FLAC, and an ALAC file is held rather than converted
found: in the build of #1393, U1077, 2026-12-08.
issue: no
---

**The mechanism.** The brief says a file with no other copy is resampled "to 24 bit FLAC". `intake/convert.py` keeps the container instead (FLAC stays FLAC, WAV stays WAV, AIFF stays AIFF, each 24 bit), so the tag block, a WAV's RIFF INFO list and an AIFF's text chunks are carried whole and read back; moving a WAV's ID3 frames or INFO list into Vorbis comments would translate tags, which the brief's "keeps every tag" forbids losing. An ALAC `.m4a` is not converted at all and is held with "convert it to 44.1, 48 or 96 kHz by hand".

**Measured cost.** A converted WAV or AIFF is larger than the same audio in FLAC would be. A hand dropped hi res ALAC file does not land until converted by hand; Bandcamp downloads take FLAC first, so the only producer measured is a hand drop.

**Closes when:** Phillip rules: keep the container (the conservative call taken here), or write FLAC with a tag translation tested over every frame and atom kind, and convert ALAC the same way. Ledger only.
