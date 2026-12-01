---
title: A Trash that passes the swipe check and refuses the move leaves the row out, and the installed row clean
found: at the review of #1280, U1036, 2026-12-01.
issue: no
---

**The mechanism.** `trash.reachable` handles a link to nothing at the Trash folder itself but walks past one higher up (`_nearest_existing` follows the link to a writable folder), and a Trash sealed between the write handle's check and the move is not asked again. Either way the row leaves, the move refuses, the file stays (as before U1036, named in the report), the run is kept `applied`, and `--installed` reads no Trash refusal, since it reads only kept refusals.

**Measured cost.** Both planted by hand at the round two review; no producer on a Mac driven.

**Closes when:** `reachable` refuses a dangling link on any component, and a refusal at the move is kept where `--installed` reads it.
