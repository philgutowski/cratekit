---
title: The storage margin binds every pack size, not only As many as fit
found: at the build of #1313, U1047, 2026-12-02.
issue: no
---

**The mechanism.** The brief names the margin (the greater of 500 MB and a tenth of the browser's quota) for As many as fit. `pack.js` `fits()` reads it before every deal whatever the size, so a fixed 2000 or 5000 on a phone with little free space stops at the margin with `The pack stops here to leave room for your answers.` A conservative call, so the outbox (U1042) always keeps room.

**Measured cost.** None to answers; a phone short of space holds fewer than the size chosen and says why. Driven by `margin_binds_every_size`.

**Closes when:** Phillip confirms the margin for every size, or asks that a fixed size ignore it. Ledger only.
