---
title: An outbound or label import job parks on an unreadable keychain, and no test kills its removal
found: at the review of R-2163, #1140, 2026-12-01.
issue: no
---

**The mechanism.** `account.resolve` and `catalogue.resolve` turn an
`AdapterBroken` (an unreadable keychain) into a run scoped
`credential-missing`, which R-2163's `parking()` parks. No test drives that
road.

**Measured cost.** None today: driven by hand at the review, the job blocked
with 0 logins and the `repair-credential-store` remedy, and finished once the
keychain read again. Removing the translation killed none of 74 files.

**Closes when:** a test drives a job over an unreadable keychain to blocked,
then done. Ledger only.
