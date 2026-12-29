---
title: The phone's Approve counts "1 vocal tag" where its last apply line counts "1 vocals answer", though a No writes no tag
found: at the review of #2007, U1225, 2026-12-29.
issue: no
---

**The mechanism.** The Approve line in the phone page and its example in `docs/GUIDE.md` have said `vocal tag` for every vocals answer, a No among them. The last apply line, which counts vocals since U1225, says `vocals answer`, since a No on a row with no tag writes nothing.

**Measured cost.** Wording alone, read in the page and not driven: the count is the same in both.

**Closes when:** the Approve line, its browser scenarios and the GUIDE's example say `vocals answer`. Ledger only.
