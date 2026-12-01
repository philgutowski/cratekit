---
title: The menu bar app knows a gate's no answer by a fixed list of words, not from the registry
found: at the build of #1087, U968, 2026-12-01.
issue: no
---

**The mechanism.** The card asks every option but the gate's no answer to ask one confirmation. A `GateSpec` declares no answer as such, so `GateScreen.noAnswers` names the three the registry uses today: `abort`, `stop` and `skip`. A later gate whose no answer is another word gets a confirmation on that word too, and an explicit gate asks one on every option, both the conservative side.

**Measured cost.** None today: every gate in the registry ends in one of the three (measured over `registry.ENTRIES`). A new word costs one extra confirmation, never an answer without one.

**Closes when:** `run show` carries which option answers no, read from the registry. Ledger only.
