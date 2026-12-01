---
title: A hearts sweep or an export whose session is rejected part way through is told resuming cannot succeed
found: at the review of R-2163, #1140, 2026-12-01.
issue: yes
---

**The mechanism.** A write rejected after the open fails its item through
`account.provider_failure` with an item scoped, non retryable
`credential-missing`, and drops the session; the next item's open parks
(R-2163). Once the session is renewed, the resume runs the rest and, since
R-2163, ends FAILED counting the items an earlier run failed. The verdict reads
the failed item's cause as permanent, so the job says resuming it cannot
succeed and `crate job resume` refuses `job-not-retryable`, although on the
renewed session the failed item would now succeed.

**Measured cost.** Driven at the review over the outbound adapter's fake
client: a three heart sweep left one heart unwritten, an export of 150 left
100 tracks off the playlist. Before R-2163 the same input ended FAILED with
the same refusal, so the wording is base's; R-2163 stopped the resume
reporting success over it. Whether the live provider's login rejects after
a write's `Expired token` (R-888) is unmeasured.

**Closes when:** the item a session rejection fails is released for the
resume, or its cause is retryable once the session is renewed, with a test
driving the sweep and the export to every item done. It earns an issue by the
board bar (b) and (c): the product says resuming cannot succeed, and the
person must queue the whole sweep or export again.
