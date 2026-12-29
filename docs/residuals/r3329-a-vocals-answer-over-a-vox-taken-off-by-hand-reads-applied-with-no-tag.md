---
title: A Vocals answer in Sift on a track whose vox was taken off by hand in rekordbox reads applied, and no tag is added
found: at the review of #2075, R-3329, 2026-12-29.
issue: yes
---

**The mechanism.** `vocals.plan_vocals` never adds back a value a person took off in rekordbox (U1026), since the two cannot be ordered, and settles the answer as applied all the same.

**Measured cost.** Driven through the gate: `vox` on and recorded, taken off by hand, then Vocals answered and applied. The run exits 0 and the answer reads applied, the row carries no `vox`, and Sift shows No vocals "by hand" right after the person said Vocals. The guide says a Vocals answer adds the tag. It earns an issue as the product saying something false.

**Closes when:** the answer is settled with the reason it added nothing, or a Vocals answer given after the tag was seen gone puts it back.
