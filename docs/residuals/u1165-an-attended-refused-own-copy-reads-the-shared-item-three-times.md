---
title: An attended login whose own provider session copy the provider refuses reads the shared keychain item three times
found: at the review of #1652, U1165, 2026-12-21.
issue: no
---

**The mechanism.** After the provider refuses this Python's own copy, `provider_session._from_own` reads the shared item again to tell the own copy from the shared one, then the fallback login reads it once more, so an attended run asks the shared item three times where it asked twice before U1165. Every `secrets.get` on macOS also reads this Python's own item once, with interaction not allowed; no credential but the provider session is ever saved as a refresh, so no other credential has one.

**Measured cost.** Driven on the Security double: three interactive reads, no dialog counted. An item already answered Always Allow raises none on a Mac; whether a one time Allow raises a second dialog is unmeasured, since the double does not model it.

**Closes when:** the materialised scope carries whether it started from the own copy, read once, or a sitting reads no second dialog. Ledger only.
