---
title: A staging folder or library root through a symlink loop makes the night pass an internal error
found: at the second review of #1119, U982, 2026-11-30.
issue: no
---

**The mechanism.** `preflight.mount_location_ancestors` resolves the path it
is asked about. On Python 3.12, `Path.resolve()` raises `RuntimeError` on a
symlink loop (3.13 resolves it), and `_drives_mounted` and `mkdir_private`'s
callers catch `OSError` only, so `crate sync night` answers `internal-error`,
"this is a defect; report it". `main` goes past it, to fail later.

**Measured cost.** Driven by the review through the CLI with the staging
folder configured through a loop made by hand with `ln -s`, outside the mount
folder and as the slot itself. Nothing loops and nothing is made; the person
is told it is a defect rather than that the path loops. No producer but a
hand made link.

**Closes when:** the resolve in `preflight` reads a loop as a path it cannot
answer (raising an `OSError` naming the path, or answering no slot), and the
night names it. Ledger only.
