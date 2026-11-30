---
title: That rclone touch creates a marker in an archive root or mirror folder that does not exist yet was not measured on real rclone, and a first backup now stops on it
found: at the review of #1107, U977, round two, 2026-11-30.
issue: no
---

**The mechanism.** A first backup to an absent destination writes its marker
with `rclone touch REMOTE:PATH/library-volume.<id>` before anything is sent,
and a marker that cannot be written stops the files portion. The local
remote fake used by the suite makes the parent folders itself; rclone was not
installed in the container that built U977 and its download was refused, so
no test ran the listing or the claim through the real rclone fixture.

**Measured cost.** Not driven. If a remote's `touch` refused a missing
parent, every first backup to a new folder there would stop before sending,
said in its refusal.

**Closes when:** the attended sitting for the second library (#1108) watches
its first claim land on the real remote, or a real rclone test drives it.
Ledger only.
