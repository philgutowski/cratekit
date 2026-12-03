---
title: A first keychain add with nobody at a terminal is not told it may not ask
found: at the review of #1349, U1061, 2026-12-03.
issue: no
---

**The mechanism.** `MacSecurity.add` sets neither the authentication UI attribute nor the legacy interaction switch, unlike `read` and `update`, so a first add on a locked login keychain with nobody at the Mac may raise the unlock dialog and wait. Unchanged by U1061, which reads first and adds only an absent item.

**Measured cost.** Not driven; a first add happens at `crate login` or setup, at a terminal, in every flow seen so far.

**Closes when:** `add` runs under `_asking(False)` when unattended, with a test through the bindings double. Ledger only.
