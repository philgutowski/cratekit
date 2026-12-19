---
title: An account opened with no configuration is still told the ledger does not record a playlist by remove_playlist, and the heart and root refusals fold it in too
found: at the build of #1607, U1150, 2026-12-19.
issue: no
---

**The mechanism.** U1150 split `TidalAccount._vouched`, so a move or a track removal on an account opened with no configuration is refused `no-configuration`, naming `open_account(config.load())`. `remove_playlist` keeps its own guard, `self._cfg is None or not ledger.product_made(...)`, so the same mistake there still reads "the outbound ledger does not record the playlist ... as one this product created" under `not-product-made`. `remove_heart` folds a missing configuration into `heart-not-reserved`, and `remove_root_playlist` into `ledger-claimed`, whose message does say "or no ledger could be read". The card named `_vouched` alone, and #1608 works in `remove_tracks` beside it, so the others were left as they were. No write is allowed by any of them with no configuration.

**Measured cost.** Not driven. A hand script removing a whole playlist or a heart on an account opened with no argument is told the wrong reason, as the session of 2026-12-18 was for a track removal; nothing is written either way.

**Closes when:** each of the three refuses a missing configuration with `no-configuration` before its own reason, by the same split. Ledger only: a misleading message on a refusal that already writes nothing.
