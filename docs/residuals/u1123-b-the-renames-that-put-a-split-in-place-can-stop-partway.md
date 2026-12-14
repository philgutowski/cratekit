---
title: The renames that put a split's files in place can stop partway and leave partial files
found: at the review of #1537, U1123, 2026-12-14.
issue: no
---

**The mechanism.** Once every file of a split is whole, each hidden partial is renamed over its final name in turn (`master_split.split`). A rename that fails, as when a final path is a directory under `--overwrite`, stops the loop: the files before it are in place, the partials after it stay on disk.

**Measured cost.** Not driven past the reviewer's reading; the only route found is contrived.

**Closes when:** a final path that is not a regular file is refused before any write, and a failed rename removes the partials left. Ledger only.
