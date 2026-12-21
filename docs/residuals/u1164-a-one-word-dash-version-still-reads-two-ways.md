---
title: A one word dash version such as Title - Edit still reads two ways and is never listed without a person
found: at the build of #1651, U1164, 2026-12-21.
issue: no
---

**The mechanism.** The brief asks that `Title - Edit`, `Title (Edit)` and
`Title [Edit]` be one title and version. Brackets of either kind, and a dash
tail of two words or more (`Title - Radio Edit`), already are. A one word
dash tail is `match.split_ambiguous`'s reading, kept both ways, and
`candidates.sole_exact` refuses any row with two readings, so the row is
offered for review rather than listed. U1164 left the gate unchanged.

**Measured cost.** Driven on fakes
(`test_a_one_word_dash_version_still_reads_two_ways_and_is_not_listed`): one
review answer per such row; nothing wrong is listed.

**Closes when:** `sole_exact` lists a row with two readings when exactly one
reading has exact candidates under one identifier, or the brief drops the
one word dash case. Ledger only.
