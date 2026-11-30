---
title: An outbound job under another account fails every item for good and says a resume cannot succeed
found: at the review of #1106, U976, 2026-11-30.
issue: yes
---

**The mechanism.** A hearts sweep or an export job whose session signs in as an
account other than the library's is refused `provider-account-mismatch` per
item. The outbound handlers park only a rejected login, so each item fails, not
retryable, and the job ends FAILED. An open the binding refuses holds nothing,
so the sweep logs in once per item. A rejected session takes the same road
today, in code U976 did not write; U976 adds a common trigger for it. The
download handler parks on the binding (`account_binding.parks`).

**Measured cost.** Driven at the review: a hearts sweep made 2 logins for 2
items, an export 1 for 3; both ended FAILED, and `crate job resume` refused with
"resuming it cannot succeed" although it would succeed under the right login.
The queued work must be queued again.

**Closes when:** the outbound handlers park on `account_binding.parks` as the
download handler does, a test drives a sweep under another account, then the
right account, and the resume lands it.
