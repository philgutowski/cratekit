---
title: A row landed before landings recorded their rows cannot be taken out by intake unland
found: at the build of #1613, U1156, 2026-12-19.
issue: no
---

**The mechanism.** `crate intake unland` takes a row only when a native landing's session record of this database names it under the UUID it holds now (`collection_landed`, R-1037). A row an intake file landing made, or one a native landing made before R-1037 recorded its rows, has no such record and refuses as no Cratekit landing's, the conservative reading of the card.

**Measured cost.** A refusal, never a wrong removal; such a row still needs rekordbox's own Remove from Collection at an attended sitting. How many rows of the live library are of that age was not measured.

**Closes when:** Phillip asks for older landings to be read from another record, or never. Ledger only.
