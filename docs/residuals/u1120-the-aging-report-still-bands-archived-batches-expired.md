---
title: The intake aging report still bands a batch in INBOX / Archive as expired past intake_expired_days, though it is kept for good
found: at the build of #1523, U1120, 2026-12-12.
issue: no
---

**The mechanism.** U1120 kept `reports.intake_expired_days` for the intake
aging report only (`modules/reports/aging.py`), which bands every grouping
under the intake display at any depth. Since an archived batch now stays in
`INBOX / Archive / <year>` for good, the report will call more of them
expired every month, a word that once meant the rotation would remove it.
`config_validate` also still refuses an `intake_expired_days` below
`intake_stale_days`, a pair the rotation no longer reads.

**Measured cost.** A wording on a read only report; no write. The report is
in no live row of `docs/cutover.md`. Not driven.

**Closes when:** the aging report skips Archive or drops its expired band,
and the key and its pair check are retired by a removal card (METHOD's
Retired code goes). Ledger only.
