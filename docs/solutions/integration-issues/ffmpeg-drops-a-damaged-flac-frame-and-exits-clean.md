---
title: "ffmpeg drops a damaged FLAC frame, exits 0 and says nothing, so a clean decode is not a whole one"
date: 2026-12-22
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
tags:
  - ffmpeg
  - flac
  - decode
  - u1198
---

# ffmpeg drops a damaged FLAC frame and exits clean

U263 found that ffmpeg can exit 0 over a damaged M4A and says so on stderr,
so its decoder reads any complaint as a failure. **A FLAC is worse: it can say
nothing at all.** Measured on ffmpeg 6.1.1: 2,000 zeroed bytes in the middle of a
two second FLAC decoded 279,072 of 352,800 bytes, exit 0, stderr empty, with
`-v error -xerror`. The parser skips to the next frame it can read. The same
file cut in half does report an error, so a truncation test does not find this.

What holds is the header: `decode.pcm_digest` compares the samples that came
out with the length the file declares, exactly for FLAC and WAV, whose headers
count the samples, and within a tenth of a second for the rest, whose headers
count the encoder's padding. A header that declares no length makes no claim,
and the samples are taken as they are.

A test for damage must damage the middle and leave the length alone, and one
over two files damaged ALIKE is the one that catches an equality check.
