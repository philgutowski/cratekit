---
title: The keychain access probe adds and changes its item with calls Cratekit does not make
found: at the review of #1349, U1061, 2026-12-03.
issue: no
---

**The mechanism.** `scripts/keychain_access_probe.py` adds its throwaway item with `security add-generic-password -T` and changes it with `SecKeychainItemModifyAttributesAndData` from the first named program; Cratekit adds with `SecItemAdd` carrying an access object and changes with `SecItemUpdate`. The partition list the probe prints is therefore the security tool's, which may make every Python's read answer `would ask` straight after the add.

**Measured cost.** Unmeasured; no container has a keychain. The design U1061 chose does not depend on it, since it changes no shared item.

**Closes when:** the probe runs at a sitting and its three lists are read; if the add's partition hides the effect, the helper makes the add and the update through the same calls Cratekit makes. Ledger only.
