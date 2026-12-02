---
title: The double of keyring's bindings models every Security constant as a string, so a literal where api.k_ belongs passes
found: at the review of #1322, U1052, 2026-12-02.
issue: no
---

**The mechanism.** In `tests/test_keychain_approval.py` the double's `k_` returns the constant's name and its `create_query` makes that a `("CFString", name)`, the same as a literal string. Replacing `api.k_("kSecUseAuthenticationUIFail")` with the bare string in `MacSecurity._query` passes all 39 tests. On the Mac it would send a CFString instead of the constant, so an unattended read could prompt. On the base before U1052 as well.

**Measured cost.** Driven in review as a mutation that survives. No code produces the literal; the cost is a guard the cloud suite cannot see.

**Closes when:** the double's `k_` returns a distinct constant object the query keeps apart from a CFString. Ledger only.
