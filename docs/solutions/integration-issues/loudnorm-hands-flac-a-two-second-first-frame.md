---
title: loudnorm's linear mode hands the encoder a two second first frame, which ffmpeg 9 opens FLAC with
date: 2026-12-01
category: integration-issues
module: "src/cratekit/modules/tools/mastering.py"
problem_type: integration_issue
component: mastering_encode
root_cause: version_default_changed
resolution_type: code_fix
severity: high
symptoms:
  - "crate master refuses every recording on ffmpeg 9.0.2 with [flac] invalid block size: 88184 (95984 at 48k), then Error while opening encoder"
tags: [ffmpeg, flac, loudnorm, mastering, frame-size]
---

**The symptom.** On ffmpeg 9.0.2 the normalize and encode stage refused every
recording: `[flac] invalid block size: 88184`, `Error while opening encoder`.
U983 guessed the CLI's `-ar` and `-sample_fmt` and moved them into the chain;
that was not it.

**The cause, measured on ffmpeg 6.1.** The apply chain, loudnorm with
`linear=true` then `aresample` and `aformat`, emits a first frame of about two
seconds: 88184 samples at 44.1k, 95984 at 48k, 191984 at 96k (read with
`ashowinfo` appended to the chain and `-f null`). FLAC's largest block is
65535. ffmpeg 6.1 opens the encoder at its own size (4608 at level 8) and cuts
the filter output to fit; 6.1's FLAC encoder opened with `-frame_size 88184`
prints exactly the Mac's two lines. That 9.0.2 opens the encoder with the
first frame's size is argued from the matching numbers, not read on 9.

**Since U1253** the chain holds no loudnorm: the master is one `volume` in
double precision. The block size stays stated, so no build picks it.

**The fix.** State the block size twice: `asetnsamples=n=<block>:p=0` ends the
chain, and `-frame_size <block>` opens the encoder, the block being the one
level 8 picks for itself (`flac_block_size`), so a master is byte identical
on 6.1. A test of the frames reaching FLAC must read the chain, not the
master, since 6.1 re-chunks and a master reads clean there either way.
