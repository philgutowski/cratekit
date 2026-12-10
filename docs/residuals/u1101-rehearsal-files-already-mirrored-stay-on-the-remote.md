---
title: Rehearsal files already mirrored stay on the remote after the backup starts leaving them out
found: at the review of #1462, U1101, 2026-12-10.
issue: no
---

**The mechanism.** U1101 adds the library's rehearsal areas to the mirror's excludes. The mirror's sync passes no `--delete-excluded`, so by rclone's documented behaviour a file already on the remote under an excluded path is neither updated nor removed, and `restore bare-metal` would pull it back. Separately, the exclude set is part of the backup record, so the first backup after this lands is a full check (`manifest_mismatch` reads "kept for another exclude set").

**Measured cost.** The full check was driven at the review. The rclone behaviour was not, since no rclone runs in the container. The cost is about 2.7 GB of scratch kept on the remote, and a first backup after landing that is slower than the card's timing comparison assumes.

**Closes when:** a one off `rclone delete` of the rehearsal folder on the mirror at an attended sitting, or a mirror run with `--delete-excluded` scoped to it, and the attended timing is read from the second backup after landing. Ledger only.
