---
title: A track dragged into a Peak playlist in rekordbox without the mark is kept by adopt move, and still moved by a phone's band answer or an account edit and given its level's band by the next resort
found: at the review of #1542, U1125, round one, 2026-12-17.
issue: no
---

**The mechanism.** A track is Peak when its file carries the mark. One a person drags into a Peak playlist in rekordbox carries none. `adopt move` lists it as left, `in-peak-without-the-mark`, and never moves it out (`adopt.move.unmarked_in_peak`). Two things a person does still move it: a phone's Low, Med or High answer (`swipe apply`, the general refile) and an edit on the account that puts it in a band, each of which takes it out of the Peak playlist for the band named. And `route resort`, which adds and never removes, adds it to the band its level names, so it then sits in both.

**Measured cost.** Driven by the reviewer on U1024's fixture: a hand made Deep House / Peak holding unmarked row 1, then a phone `high` answer, and row 1 leaves Peak and joins High. The answer is the person's own, so what is lost is a placement they made by hand and then answered over. `docs/GUIDE.md` says so and names `crate tag peak` as how to keep it.

**Closes when:** Phillip says a hand placed, unmarked Peak track should be treated as marked (the phone's answer then asks, or `adopt move` offers to mark it), or confirms the mark is the only thing that makes a track Peak. Ledger only.
