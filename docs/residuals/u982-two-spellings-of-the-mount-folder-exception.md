---
title: The mount folder exception is spelled twice, in preflight and in session_ack
found: at the build of #1119, U982, 2026-11-30.
issue: no
---

**The mechanism.** `preflight.away_slot` asks whether the path's containing
mount is at or inside a mount folder, the rule
`session_ack._on_a_volume_in_the_mount_folders` already asks for the
acknowledgment (R-2096). U982 kept `session_ack` out of its files, so the
rule has two spellings; a fix to one (the Mac's firmlink, another residual of
this unit) can miss the other.

**Measured cost.** None today: both answer alike on every layout the two
suites drive. A maintainer's cost.

**Closes when:** `session_ack` asks `preflight.away_slot`, or a shared
`preflight` predicate, and its own helper goes. Ledger only.
