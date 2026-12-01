---
title: A hearts sweep, an export or a label import whose app credentials are rejected, or whose provider is down at the open, still fails each item
found: at the review of R-2163, #1140, 2026-12-01.
issue: yes
---

**The mechanism.** R-2163 parks these jobs on a run scoped
`credential-missing` raised at the account or catalogue open. Two run scoped
refusals reach the item boundary outside that open and still fail the item:
Cratekit's own app credentials rejected on a catalogue lookup after the open
(`credential-missing`, run scope), and the provider unreachable at the open
(`unavailable-transient`, run scope, out of R-2163's scope by its plan).

**Measured cost.** Driven at the review on a three item hearts sweep. App
credentials answered 401: every item failed, 12 app requests, the job FAILED
on `no-evidence`, and `crate job resume` refused `job-not-retryable`, saying
resuming cannot succeed. The login answered 503: 3 logins for 3 items, every
item failed, FAILED, and the resume refused with the provider back. Base
drives both identically.

**Closes when:** a run scoped refusal from the app credential lookup and from
an outage at the open parks these jobs as R-2163's session refusal does, with
a test driving each, then the fixed state. It earns an issue by the board bar
(b), as R-2163 did: the product says resuming cannot succeed when it can.
