---
title: crate swipe clips status prints no summary in its human form, only the verb's ok line
found: at sitting 117, A250, 2026-12-02.
issue: no
---

**The mechanism.** `crate swipe clips status` on the Mac printed `swipe.clips: ok` and the run line and nothing else, while `crate --output json swipe clips status` carried the summary (`held_clips` 11109, `held_short` 11089, covers, bytes) with an empty `checks` list. The human renderer draws checks, and the status path puts its counts only in `summary`, so a person reading the terminal sees no counts.

**Measured cost.** At sitting 117 the count of short clips A250 asks for was read from the JSON form instead; a person following A250's step 3 or U1049's instructions at a terminal sees nothing to read.

**Closes when:** the human form of `swipe clips status` prints the held, short and no cover counts and the bytes, with a test that reads them. Ledger only.
