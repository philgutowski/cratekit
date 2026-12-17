---
title: A set landing whose by_target gives two held members one row writes fewer than its gate counted
found: at the review of #1561, U1136, 2026-12-17.
issue: no
---

**The mechanism.** `SetPlaylistPlan.held` keys an owned member by its content id and a landed member by the target the landing makes a row of (`src/cratekit/intake/set_playlist.py`). The gate's `set tracks` and `write_members` both read it, and `write_members` still takes `dict.fromkeys` over the rows it resolves. When the native landing's `by_target` maps a landed member's target to a row an owned member already holds (a PRESENT row), or maps two targets to one row, the write holds one membership where the gate counted two, the symptom U1136 fixed for repeats a plan can see. `label_filing` has the same shape on the same `by_target`: its gate counts distinct targets and its `write` takes `dict.fromkeys` over the ids it resolves (read at the round two review, not driven, older than U1136).

**Measured cost.** Driven at the unit level with the real `facts` and `write_members` and stubbed row helpers: gate 2, written 1, left 0, in both shapes. Not reached through the real landing: three candidates were driven (`intake land --set` with an owned row at the target path the landing would choose, its file kept, its file removed, its file and folder removed) and none produces it, since the landing moved the batch to a fresh folder and nothing read as already present. Reachability is unmeasured.

**Closes when:** the native plan passes the content ids it already knows for PRESENT targets into `plan_for_landing`, so a landed member on a present row is keyed by that row, with a driven landing that reaches it. Ledger only: no driven input reaches it.
