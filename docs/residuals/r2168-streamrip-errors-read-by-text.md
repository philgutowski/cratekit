---
title: streamrip's status errors are classified by their text, so a track id holding 404 reads as not found
found: at the review of #1143, R-2168, 2026-12-01.
issue: no
---

**The mechanism.** streamrip raises aiohttp's `ClientResponseError`, which
carries `.status` and a text naming the URL. `classify_unavailable` reads a
status off `response.status_code`, which these errors lack, then falls back
to finding "404" in the text, which the URL holds for a track id containing
it. A 401 on any track reads as a transient, never as `auth-failed`.

**Measured cost.** Driven at the review of #1143 on errors shaped from
memory of aiohttp, not installed: key 140455 with a 502, 429 or 401 read
`unavailable-permanent`; key 123456 with a 502 read transient.

**Closes when:** the adapter reads `.status` off the tool's errors and
answers the contract's vocabulary itself. Ledger only.
