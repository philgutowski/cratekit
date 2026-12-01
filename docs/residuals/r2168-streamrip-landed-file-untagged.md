---
title: A file the streamrip adapter lands carries no tags
found: at the review of #1143, R-2168, 2026-12-01.
issue: no
---

**The mechanism.** streamrip 2.1.0 tags a file in its media layer's
postprocess, which the adapter does not reach: it downloads the stream bytes
from `get_downloadable` alone, so the landed file is untagged.

**Measured cost.** Driven at the review of #1143 with a real untagged FLAC
through `acquire.cli.handle`: the file read name = the track id, artist and
genre empty.

**Closes when:** the adapter tags the landed file from the track answer, or
the intake fills the tags from the provider. Ledger only while the adapter is
the recovery path.
