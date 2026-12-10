---
title: The approval window offers Approve on the rekordbox pair gate whose verdict reads none, and the engine then refuses it
found: at the build of #1447, U1095, 2026-12-10.
issue: no
---

**The mechanism.** The menu bar app reads a gate's rehearsal verdict, and
disables Approve over one it may not apply, only on the landing's gate
(`app/Sources/CrateEngine/GateScreen.swift`, `name == landingGate`). The
rekordbox pair gate now carries `rehearsal_verdict` too (U1095), shown among
its facts, and the pass rehearses before it leaves the gate waiting, so the
window normally reads `equal` or `skipped`. When the pass could not rehearse
(`summary.pairs.rehearsal.verdict` `failed`), the window still offers
Approve, and the engine refuses it `rehearsal-required`, writing nothing.

**Measured cost.** Driven in `tests/test_sync_pair_rehearsal.py`: the
refusal, nothing written. A tap that cannot succeed, said after the tap
rather than before. No Swift change was made, as the card allows.

**Closes when:** the app reads the verdict on `sync.pair.rekordbox` as it
does on the landing's gate, a card of its own. Ledger only.
