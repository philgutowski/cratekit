---
title: A keychain save macOS admits whose read back it then refuses says nothing was read or changed, after changing the item
found: at the review of #1208, U1013, 2026-12-01.
issue: no
---

**The mechanism.** `secrets._mac_save` updates in place, then reads the value back with the same interaction rule. If macOS admits the update and refuses the read, `_approval_needed(name, "read")` says "Nothing was read or changed", and the index is not told the name.

**Measured cost.** Driven only over a double that admits any update: exit 30 `keychain-approval-needed`, the false sentence, the item holding the new value. Whether macOS gates update and read differently for one program was not measured.

**Closes when:** the read back's refusal after a successful update says the value was saved and only its read back was refused, or the Mac shows the two are gated alike. Ledger only.
