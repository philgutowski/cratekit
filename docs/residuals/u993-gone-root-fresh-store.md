---
title: With an ordinary library root gone, the service and the phones verbs make a fresh empty answers store and say a paired phone is not paired
found: at the review of #1157, U993, 2026-12-01.
issue: no
---

**The mechanism.** `store.open_store` makes its directory, so a library root that is an ordinary folder and has moved away gets a fresh `answers.db`: a valid token answers 401 "pair it again", `swipe phones` lists nothing as ok, `swipe pair` mints a code into it. The store's behaviour is U985's; this card adds its consumers. A root under an absent mount slot is refused `library-volume-not-mounted` by U982's guard, before the token is read, and that refusal names the library folder to an unpaired caller.

**Measured cost.** Driven with the root moved away under the running service. The documented setup, a root on a mounted volume, is refused, not reset.

**Closes when:** the store refuses to create itself under a root that held one before, or the service checks the root before reading a token. Ledger only.
