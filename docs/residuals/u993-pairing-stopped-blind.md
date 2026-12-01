---
title: Any page in a browser on the Mac, or any tailnet device, can stop pairing for ten minutes without a code
found: at the review of #1157, U993, 2026-12-01.
issue: no
---

**The mechanism.** The pairing route reads neither `Origin`, `Host` nor `Content-Type` (`src/cratekit/swipe/service.py`, `_pair`). Five wrong posts spend the live code and ten refuse every pairing for ten minutes; the in memory limit is global, not per caller.

**Measured cost.** Driven with cross site `text/plain` posts over loopback, not in a browser: five posts and the shown code answered 403, ten and a fresh code answered 429. Guessing stays bounded at five tries per code. A person pays a ten minute wait and a new code; nothing is paired or recorded.

**Closes when:** the pairing route refuses a request whose `Origin` is not the page's own, or the limit is kept per caller. Ledger only.
