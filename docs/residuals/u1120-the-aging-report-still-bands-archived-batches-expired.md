---
title: The intake aging report fails every batch kept in INBOX / Archive past intake_expired_days, with a remedy that no longer exists
found: at the review of #1523, U1120, 2026-12-12.
issue: yes
---

**The mechanism.** U1120 kept `reports.intake_expired_days` for the intake
aging report alone (`modules/reports/aging.py`), which bands every grouping
under the intake display at any depth, `INBOX / Archive / <year>` included.
An archived batch now stays there for good, so every one past 90 days is
banded expired, a band that meant the rotation would remove it.
`config_validate` also still refuses an `intake_expired_days` below
`intake_stale_days`, a pair the rotation no longer reads.

**Measured cost.** Driven at round one's review on an export of rekordbox's
shape (INBOX holding a batch, `Archive / 2026` holding one landed in January):
`crate report intake-aging EXPORT --as-of 2026-12-12` exits 0 with the check
`fail expired.INBOX/Archive/2026/2026-01-05 Tidal playlists`, remedy
`complete-pending-action`, though no action remains. The live `Archive / 2026`
of 49 playlists would fill the band at once and it only grows. The export
itself is rekordbox's, so the input was built by hand rather than produced.

**Closes when:** the aging report reads Archive and its years as kept rather
than expired, or drops its expired band, and the key and its pair check are
retired by a removal card (METHOD's Retired code goes). It earns an issue on
(b): the report says something false.
