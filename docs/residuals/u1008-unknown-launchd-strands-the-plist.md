---
title: when launchctl print answers neither loaded nor not found, the login item cannot be uninstalled
found: at the review of #1203, U1008, 2026-12-01.
issue: no
---

**The mechanism.** `cli/swipe_login.py: _boot_out`, through `schedule.loaded`, reads any `launchctl print` code but
0 and 113 as unknown and refuses, as the night schedule does, so with launchd
unreadable `crate swipe serve` with the uninstall flag keeps the plist.

**Measured cost.** Driven on the stand in only: the refusal names launchctl's
words and keeps the plist. Which real sessions answer another code (an SSH
login with no GUI session is the candidate) is unmeasured on Linux.

**Closes when:** the sessions that answer another code are known and either
read as not loaded or named in the refusal's steps. Ledger only.
