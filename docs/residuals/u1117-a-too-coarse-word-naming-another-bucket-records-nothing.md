---
title: A too coarse word that a taxonomy files into a bucket other than the fallback records the fallback, not that bucket
found: at review round one of #1518, U1117, 2026-12-12.
issue: no
---

**The mechanism.** `bucket_was` asks `named_bucket` first, then the fallback for a too coarse word; a taxonomy whose too coarse word is an alias of another bucket records that bucket, and one routed by the fallback tier alone records the fallback. The shipped taxonomy has neither shape.

**Measured cost.** Not in the shipped taxonomy; whether the active one has such a word is unmeasured.

**Closes when:** an active taxonomy is found with such a word. Ledger only.
