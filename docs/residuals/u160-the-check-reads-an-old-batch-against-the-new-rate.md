---
title: crate analyze check reads a batch named before U160 against the rate U160 recorded
found: at the build of #341, U160, 2026-11-03.
issue: no
---

`key_floor` is the recorded rate less three standard errors. The record rose from 158 of 299 to 184 of 300, so on 212 rows the floor rose from about 0.42 to about 0.51. A batch whose titles were named before this card, such as the 98 of 212 of 2026-10-27 at 0.46, now reads as suspect, driven by a review probe: suspect under this record, done under the old one. It is reached through the default scope too, not only by naming an old landing: `resolve_scope` defaults to INBOX / Analyze, so rows landed by an older copy and visited after a release carrying this card are read against the new floor. The visit then stops at exit 27, clears nothing and says rekordbox's result looks wrong. Rows waiting across a release were not driven on the live database. Also unchanged in shape: the floor's rate comes from the mixed sample, 0.613, while rows analysed with KEY on measure 0.563, the same gap the old record had, 0.528 against 0.468.
