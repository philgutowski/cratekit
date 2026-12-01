---
title: A mirror plan with the library's drive away now refuses where its caller promises a not frozen note
found: at the review of #1133, R-2150, 2026-12-01.
issue: no
---

**The mechanism.** `mirror_frozen.freeze` makes its folder through `config.mkdir_mounted`, which refuses with `library-volume-not-mounted` when the drive is away. `account_mirror._record` catches only `OSError` around it and promises that neither failure refuses the plan. With fresh links the ledger's `mkdir_private` refuses first and is caught, as on the base. With nothing fresh and the plans folder absent, the refusal now leaves the plan.

**Measured cost.** Driven through `add_steps` with the test harness and a leftover slot: the base answers "frozen on run", the branch refuses the plan. No sync verb was driven to `_record` with the drive away, so whether a person meets it is unmeasured. The refusal it gives is true.

**Closes when:** `_record` catches the drive refusal as it catches `OSError`, or its promise is reworded and a test pins the choice. Ledger only.
