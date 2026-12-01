---
title: With All Favorites empty, crate favorites add cannot show the genre Favorites its rows will join before its gate
found: at the build of #1153, U989, 2026-12-01.
issue: no
---

**The mechanism.** `genre_favorites.plan_refresh` refuses an empty source,
so `favorites/add.py` cannot plan the genre half until the placement fills
All Favorites. The gate then says the genre Favorites are planned after the
placement, the digest covers only that they were unread, and the half runs
after the commit with whatever it finds.

**Measured cost.** Only the first favourite of a library meets it. Driven by
the review: the gate listed no genre add, and the write made the genre
folder's Favorites holding the row, the add a refresh would make; nothing is
removed. The gate's sentence was the refusal's, corrected in the fix round.

**Closes when:** the genre plan takes an empty source when asked to plan
additions only, and the verb digests those too. Ledger only.
