---
title: A second release of one recording under the other credit spelling now refuses a row base listed
found: at the review of #1651, U1164, round one, 2026-12-21.
issue: no
---

**The mechanism.** `candidates.read_answer` marks a candidate exact by the
fold's test or by `normal_form`. When the provider lists one recording twice,
once credited as the row spells it and once under the other spelling (the
remixer billed, or not), both are exact, and `sole_exact` refuses two
identifiers. On base only the verbatim one was exact and the row was listed.
Letting the fold's test win was tried and refused: it lists a row the brief
says must refuse, two entries that normalise alike under two identifiers.

**Measured cost.** Driven by the review on fakes through `export set`
(`Lumen & Orrin - Cloudy Harbour (Orrin Remix)` against hits credited
`Lumen & Orrin` and `Lumen`): `add` on base, `unmatched` with "several match
it exactly, 2 distinct tracks" on the branch; the reason is true and the
review queue recovers it. A real provider listing a remix under two credits
was not driven.

**Closes when:** `candidates.one_recording`, which U1163 (#1650) landed to take
several exact releases of one recording, compares `normal_form` rather than
the fold's artists, title and version, so the two credit spellings of one
recording group as one. Ledger only.
