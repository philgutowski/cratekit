---
title: Four of the Stats sheet's guards kill no test, and the refused Remove path is not driven
found: at the review of #1315, U1048, 2026-12-02.
issue: no
---

**The mechanism.** In `src/cratekit/swipe/web/app.js` and `stats.js`, round two's reviewer reverted each guard against `stats_page`, `stats_tally`, `phone_approval`, `status_notice` and `mac_status`: `give()` taking a replaced unsent answer off the tally, the Stats dot following a refused Approve with none of this phone's answers waiting, `loadStats` reading the status afresh before the Mac card, and the summary counting a track's newest answer of a kind each survive. History's Remove of a refused answer taking it off the tally is not driven by any scenario either. The reviewer drove each by hand and each does what it says.

**Measured cost.** None on the branch; a later change that breaks one would pass the suite, and Stats would then count a replaced answer, miss a wait's dot, show two times for one apply, or count an older answer.

**Closes when:** `stats_page` or a new scenario drives replace then undo, a refusal with none of this phone's answers waiting, the clock moving before Stats opens, two sent answers of one kind, and a refused Remove. Ledger only.
