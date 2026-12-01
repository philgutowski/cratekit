---
title: swipe unlist trusts a landing's recorded provider id over a title match, and the head strip can take a trailing key and tempo off a real title
found: at the review of #1285, U1038, 2026-12-01.
issue: no
---

**The mechanism.** `unlist._identity` takes the provider id `account_mirror.landed_tracks` gives a content row and matches by it alone, so a row whose id a landing recorded for another track would take that track off; records that disagree already drop the id. Its title fallback reads the head off with `naming.strip_heads`, which also takes a trailing `- 1A - 100` off a title such as `Intro - 1A - 100`, so that version could match the same artist's `Intro`.

**Measured cost.** Not driven: the first needs a content id reused or a landing rolled back while its record stands (pyrekordbox ids are random 28 bit), the second a real title ending in a key and tempo that reaches the title fallback. Both were driven only through `versions` with hand made inputs.

**Closes when:** the landed id is checked against the version's title or ISRC before it is trusted, and only a leading head is read off. Ledger only.
