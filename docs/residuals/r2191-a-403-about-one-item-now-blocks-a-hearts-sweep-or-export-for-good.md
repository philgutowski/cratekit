---
title: A 403 about one heart or one track now blocks a hearts sweep or an export for good
found: at the review of R-2191, #1171, 2026-12-01.
issue: yes
---

**The mechanism.** `account.provider_failure` reads 401 and 403 alike as the
provider rejecting the session (`provider_session.SESSION_REFUSED_STATUSES`),
and since R-2191 the hearts and export workers park the job on that rejection
with the item queued. A 403 that is about one item rather than the session
(a track the account may not add, say) parks the job, and every resume meets
the same 403 on the same item and parks again, so the items after it never
run. Before R-2191 that item failed alone and the rest landed.

**Measured cost.** Driven by the review with the fake account: a hearts sweep
whose second heart answers 403 every time, resumed three times, ends BLOCKED
on `credential-missing` each time with the second and third hearts pending,
and its remedy, renewing the session, cannot clear it. Whether the real
provider ever answers 403 about one item was not driven.

**Closes when:** a rejection on a write parks only when the session is
actually dead (a 401, or a fresh session's retry of the same item answering
403 again fails the item instead), with a test driving a repeated 403 to a
failed item and the rest landed. It earns an issue because a job that cannot
finish whatever the person does is a blocked verb.
