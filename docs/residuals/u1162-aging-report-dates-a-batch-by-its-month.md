---
title: The intake aging report dates a batch named with the month at the end by the first of its month
found: at the review of #1637, U1162, 2026-12-19.
issue: no
---

**The mechanism.** `modules/reports/aging.intake_dating` dates an INBOX grouping by its name: an ISO date anywhere first, then a trailing month word as that month's first day with `month_only`. U1162 names every batch playlist `<source> <mon yy>`, so a batch that was `2026-12-20 Downloads` (dated the 20th) is now `Downloads dec 26` (dated the 1st).

**Measured cost.** Driven by the review on `aging._grouping` with today 2027-01-01: the same batch reads 12 days old and current under its old name, 31 days and stale under its new one. The report says "at most 31 days old, its name giving the month only", so it does not claim a day it cannot read; the band is pessimistic by up to a month. Not driven through `report intake-aging` itself.

**Closes when:** the report dates a batch by its landing record or its playlist's `created_at`, as `inbox rotate` does. Ledger only.
