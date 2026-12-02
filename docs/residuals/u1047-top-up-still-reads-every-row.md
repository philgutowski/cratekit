---
title: A top up and a playlist count still read every row of the pack
found: at the review of #1313, U1047, 2026-12-02.
issue: no
---

**The mechanism.** U1047's order index makes a take walk only the rows it returns and a Whole library count read none. `short()`, `dealOnce` and `makeRoom` still read every row with `getAll` on each deal, and a playlist count walks every unanswered row on the index.

**Measured cost.** Measured by the review in the container's Chromium at 5000 rows: a take 3 to 5 ms, a Whole library count under 1 ms, a playlist count 162 to 177 ms, `short()` 122 to 186 ms per deal. Not measured on an iPhone; a fill of 5000 against the fake ran in under a minute.

**Closes when:** a deal and a playlist count are measured slow on the phone, then the rows store gains a source index. Ledger only.
