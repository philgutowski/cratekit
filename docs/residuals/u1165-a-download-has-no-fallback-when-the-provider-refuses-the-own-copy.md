---
title: A download signs in from the own provider session copy alone, with no fallback to the shared item when the provider refuses it
found: at the review of #1652, U1165, 2026-12-21.
issue: no
---

**The mechanism.** `provider_session._login` retries from the shared item when the provider refuses this Python's own copy (`_OwnRefused`), but the vendored drive and the streamrip scope call `materialised_session()` and sign in from the file themselves (`acquire/vendored.py`, `acquire/streamrip.py`), so a refused own copy there blocks the job as a rejected session and the shared item is never tried. The next account verb's login falls back and replaces the copy.

**Measured cost.** Driven on the fakes only, with a client that refuses one access token. No realistic producer was found: both copies carry the same refresh token, and with a provider that rotates refresh tokens it is the shared copy that dies, not the own one (1 candidate driven, on a fixture).

**Closes when:** the download scopes retry from `secrets.get_json(name, shared=True)` on a refusal of the own copy, or a sitting sees no refusal of an own copy across a month of passes. Ledger only.
