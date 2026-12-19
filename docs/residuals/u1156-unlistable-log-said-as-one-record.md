---
title: When the session log cannot be listed, the intake unland refusal says one record could not be read
found: at round two of the review of #1613, U1156, 2026-12-19.
issue: no
---

**The mechanism.** `session.scan_log` returns the log directory itself as the one unread entry when the log cannot be listed, and `assert_whole` counts it as "1 session record(s) could not be read".

**Measured cost.** Driven by the review with the listing patched to fail: the plan still refuses, so nothing is written; the wording understates that the whole log went unread. A real producer was not driven, since the container runs as root.

**Closes when:** the refusal says the session log could not be listed when the unread entry is the log directory. Ledger only.
