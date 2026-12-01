---
title: An outage on a heart or an add after the open fails each item for good, and the job cannot be retried
found: at the review of #1172, R-2192, 2026-12-01.
issue: no
---

**The mechanism.** `account.provider_failure` (`modules/outbound/account.py`)
turns a provider failure on one item's write into an item scoped
`unavailable-transient` with `retryable` left false, though its message says
to resume the job to retry the item. A provider that goes down after the open
fails every remaining item that way; the job ends failed with no evidence of
success, and `jobs.retry` refuses it as `job-not-retryable`. R-2192 parks only
the outage met at the open.

**Measured cost.** Driven by the reviewer with a stub raising
`provider_failure` on each of three hearts: every item failed and the retry
was refused, the same on base. Not driven against a live outage.

**Closes when:** an outage after the open either parks the job as R-2191
parks a rejection, or marks the item retryable so the resume its message
names can run it. Ledger only: a rare, base behaviour, outside this card.
