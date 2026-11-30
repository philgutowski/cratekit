---
title: A hearts sweep, an export or a label import under a rejected or missing session still fails each item
found: at the build of R-2138, #1129, 2026-11-30.
issue: yes
---

**The mechanism.** R-2138 parks these jobs on the account binding's own
refusal (`account_binding.parking`). A session the provider rejects at the
open, or none stored, is refused `credential-missing` with run scope by
`modules/outbound/account.resolve` and `label/catalogue.resolve`, and the job
engine fails the item on it, so each item tries the dead login again and the
job ends FAILED. The download handler parks that road (`_acquire`). The card
said the rejected login road "may share the change"; parking it changes what
the outbound refusals mean beyond the binding, so the build kept to the
binding, the conservative call.

**Measured cost.** Not driven here. By reading, one login attempt per item on
a rejected session, and a FAILED job a resume reports as unable to succeed.

**Closes when:** the outbound and label workers park on a run scoped
`credential-missing` from the account or catalogue open as `_acquire` parks an
adapter's rejected login, with a test driving a sweep on a rejected session,
then a renewed one. It earns an issue by the board bar (b), as R-2138 did: the
FAILED job says a resume cannot succeed, false once the session is renewed.
