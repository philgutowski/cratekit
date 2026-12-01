---
title: The refused Approve's line on a phone with none of its own answers waiting is untested
found: at the review of #1205, U1010, 2026-12-01.
issue: no
---

**The mechanism.** `statusLine` in `web/app.js` says the wait's reason when this phone has answers of its own waiting or its own Approve was refused (`facts.refused`). The `phone_approval` scenario always has answers of its own waiting, so changing the clause back to `mine` kills no scenario; the line is then empty for a phone approving another phone's answers. On that path `data-waiting` stays `false`, so the line is not emphasised.

**Measured cost.** Driven by the review: the mutation leaves 35 scenarios passing; the path itself works as written when driven by hand. A display path, no write.

**Closes when:** a scenario approves with `waiting: 0` and reads the refused line, and `data-waiting` follows it. Ledger only.
