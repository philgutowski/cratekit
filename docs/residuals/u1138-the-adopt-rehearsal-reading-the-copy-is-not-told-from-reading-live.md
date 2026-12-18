---
title: No test tells the adopt's rehearsal reading its copy from one reading the live database
found: at the review of #1563, U1138, 2026-12-17.
issue: no
---

**The mechanism.** `analyze adopt --rehearse` plans with a config whose
`db_path` names the area's copy, beside the copied analysis folders, and
records the digest of that plan with the copy's share spelled as the live
one. On the fixtures the copy and the live library hold the same rows and the
same files, so a rehearsal that planned on the live database (review round
one's M13) or recorded the live plan's digest (M15) passes every test.

**Measured cost.** None to a person: both mutations still read nothing but
the live library, and the short copy refusal and the share mapping are each
killed. What is unprotected is the claim that the copy was read.

**Closes when:** a test drives a copy whose plan differs from the live one
(for instance a row's analysis changed between the copy and the plan) and
reads the rehearsal's own digest and lines. Ledger only.
