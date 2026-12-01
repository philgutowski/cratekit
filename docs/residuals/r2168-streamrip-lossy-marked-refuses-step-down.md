---
title: Under allow_lossy_marked the streamrip adapter refuses a lossy file streamrip stepped down to, naming a remedy already taken
found: at the review of #1143, R-2168, 2026-12-01.
issue: no
---

**The mechanism.** streamrip 2.1.0's `get_downloadable` steps a tier down on
its own when a manifest will not read. A lossless run handed an `m4a` is
refused in `fetch` before anything downloads, under either policy, because
the offer already read lossless and a file taken there would rest its marker
on the landing probe alone; round two drove a truncated AAC that the probe
could not read landing unmarked.

**Measured cost.** Driven at the review of #1143: policy `allow_lossy_marked`,
quality `lossless`, a stepped down `m4a` reads `refused-by-policy` with
`relax-lossless-policy`, a remedy already taken. A track the user would have
kept marked is not acquired.

**Closes when:** the source can tell the shared loop the file it fetched is
lossy, so the marker is owed whatever the probe reads. Ledger only.
