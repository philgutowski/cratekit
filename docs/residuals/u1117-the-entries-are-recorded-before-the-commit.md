---
title: tag rows and tag suggest record their genre move entries before the commit, so a failed commit leaves them behind
found: at review round one of #1518, U1117, 2026-12-12.
issue: no
---

**The mechanism.** `rows.apply_rows` records the entries after the capture and before `commit_guarded`, U339's order, so a restore takes them back; a commit that raises leaves entries for rows whose genre did not change.

**Measured cost.** Not driven. `adopt move` asks the old folder only where the genre no longer names it, so such an entry moves nothing while the genre is unchanged.

**Closes when:** the entries are written after the commit returns, still inside the session. Ledger only.
