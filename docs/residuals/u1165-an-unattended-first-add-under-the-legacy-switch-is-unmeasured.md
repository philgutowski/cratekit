---
title: Whether a first keychain add with an access object succeeds unattended under the legacy interaction switch off is unmeasured on a Mac
found: at the review of #1652, U1165, 2026-12-21.
issue: no
---

**The mechanism.** U1165 runs every unattended `MacSecurity.add` under `SecKeychainSetUserInteractionAllowed(false)`, so no first add raises the unlock dialog with nobody there (R-2516's mechanism), and `_mac_save` no longer retries a first add refused as interaction not allowed. If the switch off also refuses an add with an access object on an unlocked keychain, an unattended first save that used to succeed now refuses as `keychain-approval-needed`. The add's answer to the authentication UI attribute is not used, being unmeasured.

**Measured cost.** Unmeasured; no container has a keychain. A first add happens at `crate login` or setup, at a terminal, in every flow seen, so the shared item is unaffected there; the own copy's first add is the unattended one.

**Closes when:** the attended sitting that reads this unit's live proof sees the night's first refresh add its own copy with no dialog, or `scripts/keychain_access_probe.py` measures an add with the switch off. Ledger only.
