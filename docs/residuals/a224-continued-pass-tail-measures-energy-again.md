---
title: A continued sync pass measures energy again for every file its first tail scored, and the tail's own lines are kept by no record
found: at attended sitting 109, 2026-11-30, reading sitting 108's pass for A224 (#1018).
issue: no
---

**The mechanism.** `crate sync land` runs the tail of `tag folder`, `tag guess`, `analyze run`, `analyze restamp --scored-by` and `name apply` over the staging folder. When a pass stops after its tail (most often at the backup acknowledgment) and is continued with `crate sync land --pass-run`, the tail runs a second time. The second `analyze run` finds every file already marked analysed and scores none, so the restamp it queues with `--scored-by` that second job leaves out nothing and measures every file again. The first tail's run, which did score them, is not named. In `src/cratekit/cli/tail.py` the restamp step names only the run job the present tail drove (`chain.analyzed`). Separately, the tail's check lines go to the terminal only; the pass's tail record keeps no line per step, so a later sitting reads what a tail said only by inferring it from job payloads.

**Measured cost.** Time only. Sitting 108's pass on v0.19.0 was continued once: its second tail's restamp job carried `left_out` empty and measured all 23 files again in 32 seconds (about 1.4 seconds a file), 23 unchanged, nothing written. Sitting 109's pass, not continued, reported 3 of 3 left out. No tag changed and nothing false was said. Not driven on `main`; read there, the restamp step still names only its own tail's run.

**Closes when:** a continued tail leaves out every file an earlier tail of the same pass scored under the active calibration (the pass's tail record keeps the run job that scored each file, matched by the name the file has after `name apply`, or `--scored-by` takes every run job of the pass), with a test of a pass stopped after its tail and continued, which queues no restamp; and the tail record keeps one line per step. Ledger only: a time cost below the board bar.
