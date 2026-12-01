---
title: crate keychain allow exits 0 with outcome ok while a row says an item is still closed, and its human output drops why nothing was asked
found: at the review of #1208, U1013, 2026-12-01.
issue: no
---

**The mechanism.** `cli/verbs/keychain.py` returns an ok envelope whatever the rows say; a `needs-approval` or `denied` row is a `fail` row under an ok headline. `summary.said`, `interpreter` and `asked` are not rendered for a person.

**Measured cost.** Driven: unattended, the human output reads `keychain.allow: ok` above `[FAIL] keychain.provider-session: needs-approval`, exit 0; with Deny the same. Each row tells the truth, so nobody is told something false, only something mixed.

**Closes when:** the verb ends with a warning, or a non zero code, when any row is not readable, and the human rendering says who was asked. Ledger only.
