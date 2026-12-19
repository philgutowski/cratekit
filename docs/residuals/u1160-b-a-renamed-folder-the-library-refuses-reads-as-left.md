---
title: A mirrored folder renamed in rekordbox onto a name the library refuses is listed as a folder the library no longer holds
found: at the review of #1632, U1160, 2026-12-19.
issue: no
---

**The mechanism.** `read_library` refuses an account name two rekordbox folders take (`_twice`) and drops both folders, so their node ids never reach `mirror_tie.tie`. A folder renamed onto such a name leaves its record untied, and `add_steps` lists it with the leftover line, "the library no longer holds a folder named ...", beside the refusal of the new name.

**Measured cost.** Driven at the review with a library refusing the new name: a false sentence on the gate, nothing written or removed. Renaming one of the two folders clears both.

**Closes when:** the library hands the tie the node ids of the folders it refused, so their records are claimed and not listed. Ledger only.
