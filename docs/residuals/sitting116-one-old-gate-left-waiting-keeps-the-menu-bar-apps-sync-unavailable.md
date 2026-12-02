---
title: One old gate left waiting keeps the menu bar app's Sync unavailable, whatever run it belongs to
found: at sitting 116, U970 (#1089), 2026-12-02.
issue: no
---

**The mechanism.** The menu bar app offers Sync only while no gate waits (`SyncPass.swift`), and it counts every waiting gate in the runs folder, however old and whichever verb opened it. Sitting 116 found seven waiting, the oldest from 2026-10-31 (a backup acknowledgment, an `inbox.analyzed`, three landings and two `delete review` gates), none of them a pass the app could continue, and the menu offered no Sync until each was aborted from a terminal.

**Measured cost.** Seven `run decide ... abort` calls as `session` at Phillip's word before the first app pass could start. A person with only the app has no way to clear them, and the menu does not name which gate holds Sync.

**Closes when:** the app names the gate that holds Sync, or Sync ignores a gate it cannot continue and older than a stated age. Ledger only.
