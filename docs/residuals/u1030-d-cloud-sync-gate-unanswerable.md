---
title: The write.cloudsync.unreadable gate takes an answer that no verb opening the library reads
found: at the review of #1268, U1030, 2026-12-01; present on main before it.
issue: no
---

**The mechanism.** `crate run decide RUN write.cloudsync.unreadable proceed` is accepted with exit 0, but the continue refuses `cloud-sync-unreadable` again: the open's canary (`rb_writer.assert_cloud_sync_readable`) is reached with `force_cloud_canary` false, and no caller outside `rb_writer.py` passes it from the recorded answer. Driven on `metadata mytags-vocals --apply`; `_open` there is unchanged by U1030, so the shape is main's, and other verbs declaring the gate were not driven.

**Measured cost.** A person who answers `proceed` is refused again and cannot finish the write until the settings file reads. The refusal is honest and writes nothing; the cost is a declared answer that does nothing.

**Closes when:** a verb declaring the gate reads its recorded `proceed` into the open, or the gate is dropped from the entries whose open cannot take it. Ledger only, since the write it would allow is the risky one.
