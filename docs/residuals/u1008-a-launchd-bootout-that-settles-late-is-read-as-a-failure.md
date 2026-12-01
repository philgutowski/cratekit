---
title: A swipe login item's bootout that launchd settles late is read as a failure, and --installed exits 0 with problems
found: at the review of #1203, U1008, 2026-12-01.
issue: no
---

**The mechanism.** `cli/swipe_login.py: _boot_out` reads `launchctl print` once right after `bootout`. Real launchd can answer the bootout before the service has gone, so a replace or an uninstall may refuse with "launchd still holds the login item" while it is still leaving, as `crate schedule` does for the night's agent. Separately, `--installed` exits 0 with outcome no op whatever its `problems` list holds, where `crate schedule show` fails; the summary carries every problem as data for the menu bar app that will read it.

**Measured cost.** Not driven against real launchd, which a cloud container cannot run; on the fake the refusal is correct and running the verb again succeeds. No consumer reads `--installed`'s exit code yet.

**Closes when:** the bootout is read again for a bounded few seconds before refusing, and the menu bar card that shows the login item (filed behind the menu bar hold) decides whether problems fail the verb. Ledger only.
