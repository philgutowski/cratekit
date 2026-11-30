---
title: The rebind's terminal rule is passed by a pseudo terminal with a session answer
found: at the review of #1106, U976, 2026-11-30.
issue: no
---

**The mechanism.** The rebind refuses without a controlling terminal through
the standing `session.has_controlling_terminal` probe. A gate answer recorded
as `session` (or `app`) with no terminal, then a continue under `script`,
satisfies it.

**Measured cost.** Driven on the real binary at the review: the library was
released with nobody present. It holds no account state by construction, since
a held library refuses first (an adopted binding aside).

**Closes when:** the probe, shared by every terminal rule, says a person rather
than a pseudo terminal, or the rebind gate refuses a non person actor. Ledger only.
