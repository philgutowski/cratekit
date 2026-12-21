---
title: An own provider session copy the keychain will not let its Python read or change is never replaced, so the not stored warning repeats until it is deleted by hand
found: at the review of #1652, U1165, 2026-12-21.
issue: no
---

**The mechanism.** `secrets._own_keep` reads the own item with interaction not allowed and never changes one that answers anything but OK or absent, attended or not, so an own item this Python cannot read (a binary replaced in place at the same path, say) refuses every refresh, and each run warns `provider-session-not-stored (KeychainApprovalNeeded)`. The refusal names the item and Keychain Access; nothing in Cratekit deletes it, and `crate keychain allow` never reads it.

**Measured cost.** Driven on the Security double: three refreshes over an own item allowed to another program warned three times, the shared item untouched and every login working from it. Whether macOS ever produces such an item is unmeasured.

**Closes when:** a refresh at a terminal may ask for the own item and a person's Always Allow mends it, or `crate keychain allow` reaches this Python's own items too, or a sitting reads the case as never met. Ledger only.
