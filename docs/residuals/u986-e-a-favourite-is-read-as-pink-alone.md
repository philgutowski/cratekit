---
title: A deal reads a favourite as Pink alone, and a library with no Pink colour reads none, silently
found: at the review of #1150, U986, 2026-12-01.
issue: no
---

**The mechanism.** `deal_cli._pink` reads the Pink rows, the standing favourite signal, and catches every refusal, so a track in All Favorites that is not Pink answers `favorite: false`, and a library with no live Pink colour answers false for every track with no warning, where the favourites sweep warns.

**Measured cost.** Not driven on a real library.

**Closes when:** the deal reads favourites through the same union the favourites sweep uses and carries its warning. Ledger only.
