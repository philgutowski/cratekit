---
title: Two copies damaged alike read as one recording when their headers declare no length
found: at the review of #1701, U1198, 2026-12-22.
issue: no
---

**The mechanism.** `decode.pcm_digest` finds a frame ffmpeg dropped without a word by holding the decoded samples to the length the header declares. A FLAC copied by ffmpeg out of a fragmented MP4 declares none, so that check has nothing to read and the damaged file has a digest like any other.

**Measured cost.** Driven at the review on one such file with 2,000 bytes zeroed: a digest and no error, where the same damage in a FLAC with a length is refused. For a sync pass to act on it, two downloads must be damaged to the very same samples, and then one of two equally damaged files is moved aside and none is lost. Whether any real download lacks the length is not measured.

**Closes when:** a real download is found to declare no length and the check reads the frames instead, or the downloads are measured and all declare one. Ledger only.
