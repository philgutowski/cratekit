---
title: The keychain seam is chosen only for keyring's macOS backend, so a chainer backend or a seam that cannot load falls back to delete and add without a word
found: at the review of #1208, U1013, 2026-12-01.
issue: no
---

**The mechanism.** `secrets._security` returns the seam only when `keyring.get_keyring()` is `keyring.backends.macOS.Keyring`, and None on any exception. A keyring configured with its chainer backend on the Mac, or a framework that fails to load, uses keyring's save, which deletes and adds, and doctor's `keychain.approval` reads "not asserted: this keychain backend keeps no list".

**Measured cost.** Driven with the chainer backend: the seam is not chosen and doctor says not asserted. Whether any of the three interpreters on the Mac resolves a chainer was not measured; the default resolves the macOS backend.

**Closes when:** on macOS the seam is chosen whenever the Security framework loads, or doctor fails when it is not chosen on Darwin. Ledger only.
