---
title: A landing on the xml bridge still names its INBOX playlist date first
found: at the build of #1637, U1162, 2026-12-19.
issue: no
---

**The mechanism.** U1162 names a batch's INBOX playlist `<source> <mon yy>` on the database native medium only, in `land_native`'s planner. The xml bridge (`landing.apply` with `--export`, taken only while the intake tree is not cut over) still writes `playlist=plan.batch`, the folder's date first name, and its intake file's record names the playlist by name alone, which rotate's `recorded name` and `dated name` rules tie to the batch folder of the same name. A bridge batch is therefore also held `referenced` by `playlist redate` directly under INBOX, since rotate would lose it under a new name.

**Measured cost.** Not driven: every library this product runs is cut over to the native medium, where the change applies. A bridge landing would leave one date first name in INBOX, a name only, no track or row at risk.

The verb's `--name` help says so, naming the database native tree as where a date first name becomes the month at the end (fixed in the review's round).

**Closes when:** the bridge records its playlist's id, or retires, and names its playlist by `batch_name.inbox_base`. Ledger only.
