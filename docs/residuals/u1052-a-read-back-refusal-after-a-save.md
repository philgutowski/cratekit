---
title: A save whose read back is denied warns with no Security status, and the read's status guard kills no test
found: at the review of #1322, U1052, 2026-12-02.
issue: no
---

**The mechanism.** `secrets._mac_save` reads the item back after an update or add. A read back refused with an unknown status now carries `status`, so the warning names it, but the Deny branch of `_mac_read` (-128) raises with no status, and no test fails when the read's `status=status` is removed.

**Measured cost.** Driven in review with a scratch test: a read back of -25293 warns `CredentialBackendUnavailable with Security status -25293`; one of -128 warns the class alone. Whether an attended save can pass the update and then be denied on the read is unmeasured. Wording of one warning; no data is lost.

**Closes when:** the Deny branch carries its status and a test pins the read's status in the warning. Ledger only.
