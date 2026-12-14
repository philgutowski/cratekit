---
title: A mastered night with no stored length cuts its last set short by the progress time's rounding
found: at the review of #1537, U1123, 2026-12-14.
issue: no
---

**The mechanism.** `master split` reads the master's length from its container, or else from the last `time=` a decode prints (`mastering._length`), which ffmpeg rounds to a hundredth and reads late. A FLAC written to a pipe carries no length, so the last set ends early: driven by the reviewer on a 3605.000 s piped FLAC read as 3604.97 s, the last set 1323 samples short and its fade out ending at about 3 percent gain rather than silence.

**Measured cost.** About 30 ms off the end of the night and a fade that does not reach silence. Reachability not measured: `crate master` writes to a seekable file, so its masters carry a length.

**Closes when:** a master with no stored length is measured by counting its decoded samples, or refused. Ledger only.
