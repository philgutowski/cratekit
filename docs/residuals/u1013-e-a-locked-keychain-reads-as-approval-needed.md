---
title: A locked login keychain answers the same status as an item needing approval, so the unattended refusal may name Always Allow where unlocking is the remedy
found: at the review of #1208, U1013, 2026-12-01.
issue: no
---

**The mechanism.** With interaction not allowed, macOS answers `errSecInteractionNotAllowed` (-25308) both when an item's access list would prompt and when the keychain is locked. `secrets._mac_read` maps that status to `keychain-approval-needed`, whose step is `crate keychain allow`.

**Measured cost.** Not driven: the container has no keychain. On the Mac, a night run while the login keychain is locked would be told to allow the program, and running the allow command at a terminal would prompt to unlock, which also clears it, so the remedy still works by another road.

**Closes when:** the refusal reads the keychain's lock state (`SecKeychainGetStatus`) and names unlocking when it is locked, proven at an attended sitting. Ledger only.
