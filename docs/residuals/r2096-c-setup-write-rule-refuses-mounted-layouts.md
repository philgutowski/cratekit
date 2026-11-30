---
title: The write rule setup asks refuses a library whose volume is mounted at the mount folder itself, deeper than a slot, or at a depth the table does not declare
found: at the review of #1097, R-2096, 2026-11-30.
issue: no
---

**The mechanism.** `preflight.identity_source` refuses a root whose mount
slots all read empty, and `root_can_be_created`, the write rule's
conditional row, asks it. A slot reads empty while the library's volume is
mounted beside it: at `/media` itself with the root `/media/music`, at
`/media/user/nas/music` below two empty slots, or at `/run/media/<label>` where
the table declares depth 2. `crate session ack` composes an exception for
these in `core.session_ack._on_a_volume_in_the_mount_folders`; setup's
identity recording and its taxonomy seed (`cli/setup.py`, `_seed_taxonomy`)
still refuse them.

**Measured cost.** Driven at review round two on Linux with real mounts:
`crate setup` on the `/media` layout refuses and names the volume id flag,
and with that flag saves the configuration. What the taxonomy seed then
notes was not driven.
Not produced on a Mac, where every volume mounts one level under `/Volumes`.

**Closes when:** `preflight.identity_source` accepts a root whose containing
mount is at or inside a declared mount folder, and the acknowledgment's
exception folds into it. Ledger only.
