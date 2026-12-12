---
title: Neither half of bucket_was's fallback rule is killed alone, since the shipped taxonomy lists the blank word as too coarse
found: at review round one of #1518, U1117, 2026-12-12.
issue: no
---

**The mechanism.** `bucket_was` names the fallback for `not word.strip() or is_too_coarse_as_source(word)`, and the shipped `too_coarse_as_source` holds `""`, so removing either half leaves the other answering. The several genres file check in `genre_backfill._judged` is likewise unpinned by a test that writes two genre values.

**Measured cost.** A maintainer facing gap; a taxonomy without `""` in the list is the only one where it matters.

**Closes when:** a test on a taxonomy without the blank word pins each half, and a two value genre file pins the check. Ledger only.
