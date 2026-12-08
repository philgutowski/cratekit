---
title: The confirming lookup reads a 503 or a 404 as a dead session, and four of its five guards kill no test
found: at the review of #1416, U1085, 2026-12-08.
issue: no
---

**The mechanism.** Before a refused stream is read as the track's own (R-927),
`_VendoredSource._answers_now` looks the track up once more. A park, a rate
limit, a refusal of the product's own and a defect propagate; any other failure
returns False, so the stream's 401 is raised as `AdapterAuthFailed`. A 503 or a
404 on that one lookup therefore stops the pass as `auth-failed` with the sign
in step, though the provider was down or the track had gone. And of its five
guards only the confirm itself kills a test: removing the rate limit re raise
turns a 429 on the confirm into `auth-failed`, driven by the review, with no
suite test failing; the two park checks cover each other.

**Measured cost.** Driven on the suite's fakes by review round two. The same
input on `main` stops the pass the same way, since the 401 alone did, so U1085
did not cause it. How often a 5xx or 404 lands on exactly that lookup is
unmeasured without a live provider.

**Closes when:** only an authentication shaped confirm failure reads as the
session's, a transient one propagates so the track is retried, and a 404 is
read through `classify_unavailable`; and a drive test pins a 429 on the
confirm to a finished job. Ledger only: the remedy is wrong in a rare case the
branch did not make worse.
