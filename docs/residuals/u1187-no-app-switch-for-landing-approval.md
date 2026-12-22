---
title: The menu bar app's phone list shows no landing approval switch, so it is turned on only with crate swipe phones
found: building #1676, U1187, 2026-12-22.
issue: no
---

**The mechanism.** Landing approval is turned on per phone at the Mac by `crate swipe phones --landing-on PHONE` (U1187). The menu bar app's Phones list reads `crate swipe phones`, whose items now carry `landing`, but its Swift shows no switch for it; this card changed no Swift, by its scope.

**Measured cost.** None to safety: off is the default. A person who manages phones only from the app must use the terminal once per phone.

**Closes when:** the app's phone row shows and toggles `landing`. Ledger only.
