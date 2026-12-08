---
title: Under hi_res the vendored adapter downloads one track at a time, whatever acquisition.concurrency says
found: at review round one of #1393, U1077, 2026-12-08.
issue: no
---

**The mechanism.** `_VendoredSource` holds `_tier_lock` across the probe of the master's rate and the download, since the tool's per call `quality_audio` writes the quality of the one session every fetch shares (`acquire/vendored.py`, `_item_at_chosen_tier`). Under `hi_res`, the default, the paced pool's workers therefore download one at a time.

**Measured cost.** The round one review drove `acquire_concurrently` with concurrency 3 over six fake tracks of 0.3 s each: `lossless` peaked at 3 at once (0.70 s), `hi_res` at 1 (1.81 s). Throughput only; a download job claims one item at a time today, so the product's own path was already serial. `docs/GUIDE.md` and `docs/adapters.md` say so.

**Closes when:** the stream is chosen without writing the shared session (a session per worker, or the tool asked for the stream at a quality passed to the call alone), and a test drives three hi res downloads at once to three distinct qualities. Ledger only.
