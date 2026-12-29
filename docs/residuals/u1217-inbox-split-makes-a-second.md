---
title: crate inbox split makes a second INBOX playlist for an account playlist a landing already gave one
found: at the build of #1999, U1217, 2026-12-29.
issue: no
---

**The mechanism.** `crate inbox split BATCH --jobs JOB` names its playlists against INBOX as a landing did before U1217 (`account_playlists.named`), and never asks `inbox_join.find`. Where a pass has landed the same account playlist, the split makes ` 2` beside it, and where a person deleted that playlist the split makes it again (`inbox_join.deleted`). The next landing joins the earliest landed and its gate names the other.

**Measured cost.** One extra INBOX playlist, only when a batch landed by hand is split for an account playlist a pass also landed. The review drove the first case.

**Closes when:** the split joins the playlist the finder answers, or #2000's merge covers what it leaves. Ledger only.
