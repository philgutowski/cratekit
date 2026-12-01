---
title: The streamrip source's fetch assumes one request at a time and a key safe as a file name
found: at the review of #1143, R-2168, 2026-12-01.
issue: no
---

**The mechanism.** The source drives every coroutine on one event loop it
owns, so two threads sharing it fail with "This event loop is already
running". `fetch` joins the request key into the landed path unchecked.

**Measured cost.** Not reachable: driven at the review of #1143,
`acquire_paced` with concurrency two failed six or seven of eight tracks, but
the one caller checked passes one request per call; a key `../escaped` landed
outside staging only on a stand in that answers any id.

**Closes when:** the source runs one loop per thread or refuses concurrency,
and `fetch` names the file from a checked key.
Ledger only.
