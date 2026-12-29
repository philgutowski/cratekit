---
title: One organize can make a year's folder twice on Tidal when the first create gets no answer
found: at the second review of #2005, U1223, 2026-12-29.
issue: no
---

**The mechanism.** `crate organize` goes on to its next step after one fails. The step that files sets by year and the one that tidies the account's root both reach `move_into_year` in `organize/filing.py`, which makes the year's folder when none is recorded, and a create with no answer records none.

**Measured cost.** Driven through the verb and the client on a silent listener: two folders of one year's name. It needs both kinds of move in one run and no folder for the year yet. The refusal says to look at Tidal, the second folder is recorded and reused, and nothing is lost.

**Closes when:** a later step of one organize does not make a folder whose create got no answer. Ledger only.
