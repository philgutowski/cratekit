---
title: With no [intake_old] declared, the intake aging report still fails a batch left in INBOX / Archive
found: at the review of #1531, R-2698, 2026-12-13.
issue: no
---

**The mechanism.** `report intake-aging` names the kept folders from the
active taxonomy's `[intake_old]` (`inbox_order.archive_display`). An active
copy with that section deleted names none, so a batch already filed in
`INBOX / Archive / <year>` is aged again and, past
`reports.intake_expired_days`, reads expired with the remedy
`complete-pending-action`.

**Measured cost.** Driven by the review on a fixture export with the section
removed: the Archive batch reads expired. The producer, a person deleting the
section after a rotation has run, was not driven; the rotation itself refuses
to run without it, so reachability is unmeasured.

**Closes when:** the report reads the shipped `Archive` as kept even with no
`[intake_old]`, or the taxonomy refuses removing the section while its folder
holds playlists. Ledger only.
