---
title: U1125's peak moves were not driven through restore from a backup, adopt move's worker making a Peak playlist, or a phone showing a marked track
found: at the review of #1542, U1125, rounds one and two, 2026-12-17.
issue: no
---

**The mechanism.** Three paths were read and not driven. (1) `crate restore run` of a `tag peak` session was driven by the reviewer and puts the memberships and each file's mark back; `restore --from-backup` over such a session was not. (2) `adopt move` moving a marked track into a Peak playlist its folder does not hold yet: the plan is tested (`tests/test_peak_adopt.py`), and the worker's `trees.move_tree_membership` makes a missing target for any band, but the Peak case was not run through the worker. (3) Sift deals a card's band from the file's level (`swipe.deal_cli.energy_of`), so a marked track is shown as its level's band on the phone until U1126 adds the Peak answer.

**Measured cost.** Not driven, each of the three. The third is what a person sees today: a Peak track reads High on the phone.

**Closes when:** U1126 lands for the third; the first two are driven at an attended sitting on a copy, or in a test. Ledger only.
