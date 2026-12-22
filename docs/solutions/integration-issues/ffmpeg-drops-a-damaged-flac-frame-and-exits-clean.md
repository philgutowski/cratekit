---
title: "ffmpeg 6.1 drops a damaged FLAC frame, exits 0 and says nothing, so a clean decode is not a whole one"
date: 2026-12-22
last_updated: 2026-12-22
category: integration-issues
module: "src/cratekit/analysis/decode.py, src/cratekit/intake/one_recording.py"
problem_type: integration_issue
component: audio_decode
root_cause: silent_partial_output
resolution_type: code_fix
applies_when:
  - "Decoded audio is compared, hashed or measured, and a damaged file must not pass for a whole one"
  - "A decode is called good because ffmpeg exited 0 with an empty stderr under -xerror"
symptoms:
  - "Two FLAC files damaged alike have one digest and read as one recording"
  - "A FLAC with a zeroed stretch decodes to fewer samples than its header declares, with no error"
  - "A test of a damaged FLAC passes on ffmpeg 6.1 and fails on 9.0.2, on the message alone"
tags:
  - ffmpeg
  - flac
  - decode
  - u1198
  - u1207
---

# ffmpeg 6.1 drops a damaged FLAC frame and exits clean

U263 found that ffmpeg can exit 0 over a damaged M4A and says so on stderr,
so its decoder reads any complaint as a failure. **A FLAC is worse: ffmpeg 6.1
can say nothing at all.** Measured on ffmpeg 6.1.1: 2,000 zeroed bytes in the
middle of a two second FLAC decoded 279,072 of 352,800 bytes, exit 0, stderr
empty, with `-v error -xerror`. The parser skips to the next frame it can read. The same
file cut in half does report an error, so a truncation test does not find this.

**ffmpeg 9.0.2 does say it.** Measured on the Mac (U1207): over the same damage,
and over 40 zeroed bytes in a FLAC of 576 sample frames, the same command exits
183 with 6 or 7 lines of complaint, and exits 0 with none over the undamaged
files. So `decode.pcm_digest` refuses the damaged file on both releases, by
"could not decode the file" on 9.0.2 and by its length on 6.1.

What holds on every release is the header: `decode.pcm_digest` compares the
samples that came out with the length the file declares, exactly for FLAC and
WAV, whose headers count the samples, and within a tenth of a second for the
rest, whose headers count the encoder's padding. A header that declares no
length makes no claim, and the samples are taken as they are.

A test for damage must damage the middle and leave the length alone, and one
over two files damaged ALIKE is the one that catches an equality check. Such a
test must accept either refusal, by name, since which one comes is ffmpeg's
choice, and the length check needs its own test over a stand in decoder that
ends early and says nothing, or an ffmpeg that complains leaves it untested.
