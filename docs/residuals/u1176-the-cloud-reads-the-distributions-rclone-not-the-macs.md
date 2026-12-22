---
title: The cloud reads the backup and restore tests with the distribution's rclone 1.60.1, not the Mac's newer Homebrew one
found: at the build of #1691, U1176, 2026-12-22.
issue: no
---

**The mechanism.** `scripts/cloud_session.sh` fetches Ubuntu 24.04's `rclone` package, `v1.60.1-DEV`, while the Mac and the `macos-battery` workflow run Homebrew's current release. On the base at `e7d68eb72` no backup or restore test fails with 1.60.1, so nothing is subtracted for the version. A test that passes with one version and fails with the other is read in only one place: a behaviour newer rclone changes is seen on the Mac alone, and one only 1.60.1 shows is a cloud failure the Mac never has.

**Measured cost.** Not driven against Homebrew's version, which the container cannot fetch without a pinned download the card puts out of scope. Maintainer facing only; no user runs the cloud's rclone.

**Closes when:** the container's rclone and the Mac's are the same version, or a test failing with only one of them is found, driven and named. Ledger only.
