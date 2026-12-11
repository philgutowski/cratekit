---
title: A track a person took off a paired playlist is kept in its twin for good when the catalogue's one offer read answers not found or nothing
found: at the build and review of #1490, U1112, 2026-12-11.
issue: no
---

**The mechanism.** `RemoteAccount.track_offered` asks the catalogue once per
gone release, and a not found on that attempt (the adapter's `_call` answers
it at once, unretried) or an answer naming nothing keeps the row and records
the release kept off. A later sync never asks again, so a person's removal met
by a passing not found is never applied.

**Measured cost.** Driven on the fake catalogue only: an untold answer keeps
the row and the next sync asks nothing. The cost is a track left in a twin,
the missed removal Phillip's rule of 2026-12-09 accepts over a lost one; the
live provider's rate of a false not found is unmeasured.

**Closes when:** a kept off release is asked again on a later sync only when
its first answer was untold, or Phillip decides a missed removal is acceptable
as it stands. Ledger only.
