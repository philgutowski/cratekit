---
title: An owned whole job whose reports cannot be read is warned on every pass until the playlist is queued again by hand
found: at round two of the review of #1511, U1116, 2026-12-11.
issue: no
---

**The mechanism.** `mark_cli.owned_whole` names a job whose reports cannot be read in `unread`, and `sync land`'s `owned` row warns it. The job succeeded, so `sync all` records the playlist as swept and never queues it again; the warning repeats on every pass until a person queues the playlist by hand with `crate intake playlist` and marks and twins that job, which the refusals of `sync mark --job` and `sync twins --job` now name.

**Measured cost.** Driven by deleting one report file in a scratch copy; no producer of a damaged intake artifacts folder was found, so the reachability is unmeasured. Nothing is written or lost; the warning is true.

**Closes when:** a damaged job can be let go or re-read by a verb, or a producer is shown never to exist. Ledger only.
