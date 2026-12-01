---
title: A write's 403 alone still says the session was rejected and costs the next item a login
found: at the review of R-2236, #1183, 2026-12-01.
issue: no
---

**The mechanism.** `account.provider_failure` keeps the reason
`credential-missing`, the remedy `reauthenticate-provider` and the message
"rejected the session" for a 403 alone, now marked `refused: item` and failed
rather than parked, and still drops the held adapter, so the next item logs
in again. The card's conservative call kept the cause's shape, so a 403 that
really is a dead session still sends the person to renew it.

**Measured cost.** A person whose one heart the provider refuses is told to
renew a session that may not be dead, and resuming the job says it cannot
succeed. Each refused item costs one extra login. Driven by the review with
the fake account; the wording on the real provider was not.

**Closes when:** a write's 403 alone carries its own reason and remedy (the
item refused, nothing to renew) and keeps the held session, or the real
provider's 403 on a write is shown to mean a dead session. Ledger only.
