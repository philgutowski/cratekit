---
title: A login that fails for a reason that is not an answer from the provider now parks its job as an outage
found: at the review of #1172, R-2192, 2026-12-01.
issue: no
---

**The mechanism.** `provider_session._login` reads any login exception the
provider did not answer as a rejection as `ProviderUnavailable`, so a defect
in the client (a `TypeError`, say) becomes the run scoped
`unavailable-transient` that R-2192 now parks. The job blocks with
`retry-later` and a message saying the provider could not be reached; each
resume spends one login and meets the same defect. Before R-2192 the same
defect failed every item.

**Measured cost.** Driven by the reviewer with a fake client raising
`TypeError` from its login: BLOCKED, `retry-later`. No real client was
driven to raise one.

**Closes when:** `_login` tells an exception that carries no answer and no
network failure from an outage, and reports it as an internal defect.
Ledger only: the classification predates R-2192.
