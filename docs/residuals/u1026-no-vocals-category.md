---
title: A library with no live Vocals category reads every row as carrying no vocal tag, so a renamed category reads as hand removals
found: at the review of #1245, U1026, 2026-12-01.
issue: no
---

**The mechanism.** `vocals/mytags.py` `in_rekordbox` reads `vox_tag.vocal_carriers` answering None, no live category of the name, as no row carrying any vocal tag, as the tagger and the audit read it. A category renamed in rekordbox after a run then reads every row that carried `vox` as a hand No, and the verb adds nothing; the tags are still on the rows under the new name.

**Measured cost.** Driven at the review with the category renamed by SQL: the row read `decided: no` and nothing was written, so nothing was lost. A rename inside rekordbox was not driven. Telling a library that never had the category from one whose category was renamed needs a record of the category itself.

**Closes when:** the baseline or the verb records the category it read the tags under, and a missing one is unjudged rather than empty. Ledger only: no tag is written or removed.
