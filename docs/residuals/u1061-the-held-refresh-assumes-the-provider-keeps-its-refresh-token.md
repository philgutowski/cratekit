---
title: A held refresh assumes the provider keeps accepting the stored refresh token
found: at the build of #1349, U1061, 2026-12-03.
issue: no
---

**The mechanism.** With more than one recorded interpreter on disk, a refreshed provider session is never written back to the keychain (`secrets.set_json(..., refresh=True)` raises `KeychainSaveHeld`), so every run logs in from the session stored by the last `crate login`, refreshing again. That holds only while the provider keeps accepting the stored refresh token. If it rotates refresh tokens, the stored one dies at the first refresh and the next run fails `reauthenticate`, loudly, not silently.

**Measured cost.** Not driven against the provider. Sittings 114 and 115 are the evidence it holds: for days no refreshed session could be saved (U1052's -50) and every account verb worked. Each run now also carries `provider-session-not-stored (KeychainSaveHeld)`.

**Closes when:** a pass after this lands reads its account verbs working across a night, or a rotation is seen and the session moves to an item per interpreter. Ledger only; the next sitting reads it.
