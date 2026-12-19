---
title: An add or a rename on an account opened with no configuration is sent, since neither asks the ledger or the pairs
found: at the review of #1607, U1150, 2026-12-19.
issue: no
---

**The mechanism.** `TidalAccount._vouched`, which U1150 split so a missing configuration is refused `no-configuration`, is asked only by `order_tracks` and `remove_tracks`. `add_tracks`, `add_to_playlist` and `rename_playlist` read no record at all, so on an account opened with `open_account()` and no argument they reach the provider. The review drove `rename_playlist` on such an account and the edit was sent. The base does the same: U1150 changed no write's admission, and routing adds and renames through `_vouched` would change when a write is allowed, which the card kept out of scope. The brief's scenario "an add and a rename take the same branch" was read as the move taking it.

**Measured cost.** Not driven against a real account. Every verb and job opens the account through `account.resolve(cfg)` with a configuration, read rather than driven; only a hand script can open one without, and an add or rename to a playlist id it names goes ahead.

**Closes when:** a unit decides whether an add or a rename asks the ledger or the pairs, and refuses a missing configuration first as `no-configuration`. Ledger only: no verb reaches it.
