---
title: The delete review gate's sizes round across a unit and are display text in the JSON
found: at the review of #1286, U1035, 2026-12-02.
issue: no
---

**The mechanism.** `deletion.cli._size` picks the unit before rounding, so 999,950 to 999,999 bytes read `1000.0 KB` and 999,950,000 reads `1000.0 MB`; and `shown.files[].size` is that display string where `data.items[].size` in the same envelope is an integer of bytes.

**Measured cost.** Cosmetic, read at both review rounds; nothing is offered or trashed differently.

**Closes when:** a size rounds before it picks its unit, and the gate's JSON carries the bytes beside the readable size.
