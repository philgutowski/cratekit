---
title: The menu bar app still has three places where its words are not yet plain: the swipe service's problems, a night pass cause, and Review swipes
found: at the review of #1303, U1041, 2026-12-02.
issue: no
---

**The mechanism.** The Phones submenu still renders U1011's swipe menu: a problem reading the service names its verb (`crate swipe serve --installed could not be read`), and it nests a `Phones` submenu inside the `Phones:` line. A stopped night pass shows its cause only when the cause parsed from the night record's `line` reads as plain words (`MenuSummary.plainNight`); the glance carries no `reason` code, so a cause that names a command, a flag or a value is left to the window and the menu says only that the pass stopped. `Review N swipes...` opens the window's Phones and swipes section, which shows what waits and why but holds no apply action of its own; applying stays at the swipe apply gate or the phone.

**Measured cost.** Words only: a problem line in a submenu names a verb, and a night stop's cause can be one click further. Nothing false is said. The night parse was driven on 17 real lines by the review.

**Closes when:** the glance's `night` carries the stop's reason code and the app words each one from a table, as gates are, and the swipe menu's lines are given plain words. Ledger only.
