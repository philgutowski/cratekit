---
title: The menu bar app cannot pair a phone for a person or assign one
found: at the build of #1359, U1066, 2026-12-07.
issue: no
---

**The mechanism.** U1066 gives a phone a person through `crate swipe pair --person` and `crate swipe phones --person`, and the listing carries `person`. The menu bar app's Pair a phone and its phone submenus run `swipe pair --cap` and `swipe phones --cap` only, so a phone paired from the app has no person and makes Pink favourites until it is assigned with the verb. The brief allows either the app or the verb; Swift cannot be built in a cloud container, so the app was left as it was, its fixtures regenerated with the new key it ignores.

**Measured cost.** A phone paired from the app needs one `crate swipe phones --person PHONE phil|lisa` in a terminal before its favourites are Blue or Purple. Nothing is lost; until then its favourites are Pink, as before U1066.

**Closes when:** the app's Pair a phone asks whose phone it is and passes `--person`, and each phone's submenu offers Phil, Lisa and General. Ledger only.
