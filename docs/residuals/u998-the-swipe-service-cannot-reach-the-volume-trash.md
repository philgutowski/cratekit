---
title: The swipe service's unattended removal cannot reach the volume's Trash, so a removed row's file stays in its folder
found: at sitting 114, U998 (#1162), 2026-12-01.
issue: yes
---

**The mechanism.** `crate swipe serve`, started by its launchd login item, ran `crate swipe apply --unattended`, which took the disliked throwaway out of the collection and tombstoned it, then refused to move its file: `deletion/trash.py` found the volume's `.Trashes/501` not writable by this account (`os.access` false) and, by design, did not unlink. The same interpreter from an interactive shell reads the folder as writable. macOS guards Trash folders by its privacy controls, so the login item's process, which has no such grant, is refused there though it writes the database on the same volume.

**Measured cost.** One file left in its batch folder with its row gone, waiting for `crate delete review`. U998 stopped by its own rule, `swipe.auto_apply` turned off.

**Closes when:** U1032 (#1280, filed at the sitting) lands and U998 shows the service's removal moving the file to the volume's Trash.
