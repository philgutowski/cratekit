---
title: An empty library.keep_folders is refused at load, a call made without Phillip
found: at the build of #1344, U1059, 2026-12-03.
issue: no
---

**The mechanism.** `config_validate._validate_keep_folders` refuses an empty list, since a list naming no folder would let every playlist keep nothing and every disliked or removed track leave. The card did not say; the session took the side that removes less.

**Measured cost.** None today: the shipped list names four folders. A DJ who wants no playlist to protect a track cannot say so, and keeps one empty folder named in the list instead.

**Closes when:** Phillip says whether an empty list should mean that no playlist keeps a track. Ledger only.
