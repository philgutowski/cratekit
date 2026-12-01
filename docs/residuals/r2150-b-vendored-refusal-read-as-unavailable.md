---
title: A fetch whose staging folder's drive leaves mid run is told as a track unavailable
found: at the review of #1133, R-2150, 2026-12-01.
issue: no
---

**The mechanism.** `acquire.vendored` makes the fetch destination through `config.mkdir_mounted` before the downloader, and `acquire_one` turns the refusal into a per track `unavailable-transient`, `retry-later`. A slot whose name holds `404` reads as `unavailable-permanent`, since the classifier reads the path in the message.

**Measured cost.** Driven at `acquire_one`. The CLI makes the staging folder first through `mkdir_private`, which refuses the whole verb, so this is reached only if the drive leaves between the two. The classifier reading a path for a status code was not driven at the CLI.

**Closes when:** `acquire_one` lets `library-volume-not-mounted` through as the run's refusal, and the classifier never reads the path. Ledger only.
