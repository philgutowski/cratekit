---
title: The swipe menu's Install before any login item is read takes crate's default port, and its phones list is ordered by when a call started, not when the store answered
found: at the review of #1206, U1011, 2026-12-01.
issue: no
---

**The mechanism.** `SwipePanel` installs on the last login item's port it read; Install is also offered while the service is not read yet or its read failed, and then `crate swipe serve --install` runs with no `--port`, so a login item on another port is replaced on 8473. Separately, a phones list is kept only from a call started after the last one kept, so a read that starts after a revoke but runs its query before the revoke commits is kept, and shows the revoked phone until the next read.

**Measured cost.** Neither Swift path was driven, since the container has no Swift toolchain. The Python half of the first was: an install with no port over a login item on 9000 lands on 8473. Reaching it from the menu needs Install chosen before the launch read returns, or after a failed read.

**Closes when:** Install is withheld until the service has been read, and the phones list is replaced by the latest call to finish, read against the terminal at the next attended sitting. Ledger only.
