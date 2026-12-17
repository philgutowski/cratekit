---
title: A marked track given another genre and then a band answer sits in the old folder's Peak playlist and the new one until adopt move runs
found: at the review of #1542, U1125, round two, 2026-12-17.
issue: no
---

**The mechanism.** A mark, and a band chosen on the phone for a marked file, act only in the genre folders that file the track now (`organize.mirror_edits._peak_memberships`). After `tag set` gives a marked track another genre, the phone's band answer makes or joins the new folder's Peak playlist and leaves the old folder's, since leaving a genre folder is `adopt move`'s (U339), which takes a marked track out with its genre. A clear, by contrast, leaves every Peak playlist the track holds (round two's fix).

**Measured cost.** Driven by the reviewer: `tag peak`, `tag set "Afro House"`, a phone `high` answer, and the track is in Afro House / Peak and Deep House / Peak. `tag set`'s own closing line names `adopt move` as the next step, which settles it; `tests/test_peak_adopt.py` holds the planner's half. The whole walk through `adopt move`'s worker was not driven here.

**Closes when:** the walk is driven end to end with `adopt move` applied, or the band answer leaves a Peak playlist of a folder the genre no longer files. Ledger only.
