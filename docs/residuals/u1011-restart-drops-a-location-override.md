---
title: The menu bar app's Restart reinstalls the swipe login item from the app's environment, so a location override set at install is dropped
found: at the review of #1206, U1011, 2026-12-01.
issue: no
---

**The mechanism.** Restart and Install run `crate swipe serve --install`, which writes the night schedule's environment into the plist from the environment it runs in. The app runs crate in a minimal environment (`HOME`, the locale keys, `TMPDIR`, `PATH`), so a `CRATEKIT_LIBRARY_ROOT` or other location override set when the login item was installed from a terminal is not carried over, and `--installed` reports no problem with a plist that lacks it.

**Measured cost.** Driven in the review on the test seams: install with the override set, then the menu's uninstall and install without it, and the plist's override is gone, so the service serves the default library. Whether Phillip's Mac sets any override is unmeasured; the app's other reads already share this environment.

**Closes when:** `--installed` reports the plist's environment overrides and the app's Install passes them, or the app's environment carries the person's overrides. Ledger only.
