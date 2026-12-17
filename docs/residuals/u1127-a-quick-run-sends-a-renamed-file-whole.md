---
title: A quick run sends a renamed file whole, since only a full check moves it on the remote
found: at the build of #1544, U1127, 2026-12-17.
issue: no
---

**The mechanism.** U1127 gave the full mirror `--track-renames` on the hash strategy, so a file renamed or moved in the library whose content is the same is moved on the remote. The quick run, which is every daily backup between the weekly full checks, cannot: it is `rclone copy` over a list of paths with `--no-traverse`, and rclone tracks renames only in a `sync` that lists the destination. So a resort or a filing that moves a hundred files sends each whole, and the old names go to the dated archive.

**Measured cost.** Not measured, which is why it is not built: how many of the files a quick run sends are a removed file under another name was unknown at the sitting of 2026-12-16 (38.5 GB in 923 audio files, reasons unread). U1127 counts it from now on: a quick run's outcome carries `rename_candidates`, the added files that are a removed one's size and modification time, and their bytes.

**Closes when:** the count over a few sittings says the bytes are worth it, and the quick run gains a step ahead of its sends that, for each candidate pair, reads the remote's hash of the old name and the local hash of the new one and moves the file on the remote only when they match, leaving the send and the archive after it unchanged so a move that fails costs nothing. Or the count says it is not worth it. Ledger only: a slower backup, nothing lost.
