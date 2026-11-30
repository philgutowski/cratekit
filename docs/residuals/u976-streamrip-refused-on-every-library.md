---
title: The streamrip adapter cannot say its account, so it is refused on every library
found: at the review of #1106, U976, 2026-11-30.
issue: yes
---

**The mechanism.** `streamrip.authenticate` holds its login to the library
with `account_binding.account_of(self._client)`, which reads `user.id`. A
client that does not carry one is a session that does not say whose it is, which
the brief says is never a match, so the alternative adapter is refused bound or
unbound. Whether the real streamrip client carries the account was not
measured: the package is not installed in the cloud.

**Measured cost.** Not driven against the real tool. With the branch's fake,
every download through streamrip refuses `provider-account-mismatch`, and
`test_the_alternative_adapter_is_checked_too` pins that. The documented
recovery adapter would be unusable when the vendored one is down.

**Closes when:** streamrip's login is read for its account (or asked once, as
`ask_account` does), measured against the real package, with a test.
