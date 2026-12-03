---
title: A refresh is held whenever another interpreter is recorded, even after the item already trusts its writer alone
found: at the review of #1349, U1061, 2026-12-03.
issue: no
---

**The mechanism.** `_mac_save` counts the recorded interpreters on disk, not those on the item's access list (which it cannot read without asking). After a value recorded at a terminal has left the writer alone on the list, every later refresh is still held, so nothing is gained and the others stay locked out until `crate keychain allow` runs from each, which the `keychain-access-not-kept` warning on that recording already says.

**Measured cost.** Not driven to a cost; the warning names the step.

**Closes when:** a sitting reads whether a refresh ever needs storing (the refresh token residual), or the save learns the item's list. Ledger only.
