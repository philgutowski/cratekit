---
title: The docstring of the decoded audio digest says ffmpeg says nothing of a damaged FLAC frame, which ffmpeg 9.0.2 does not hold to
found: at the build and review of #1753, U1207, 2026-12-22.
issue: no
---

**The mechanism.** `decode.pcm_digest`'s docstring gives as a general rule that
ffmpeg drops a damaged FLAC frame and says nothing. That is ffmpeg 6.1's
behaviour. ffmpeg 9.0.2 complains and exits 183 over the same damage, so the
file is refused before its length is compared.

**Measured cost.** None to a person: both releases refuse the file. A reader of
the source is told a rule that depends on the release. The card put the module
out of scope, so the line was left.

**Closes when:** the next unit that edits the module names the release in that
line. Ledger only. R-2913, over the same function, is a header that declares no
length, a different finding.
