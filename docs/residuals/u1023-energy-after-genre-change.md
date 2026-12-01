---
title: The energy buttons describe the dealt genre after the genre is changed on the card
found: at the review of #1242, U1023, 2026-12-01.
issue: no
---

**The mechanism.** The deal reads `energy_split` and `energy_band` from the row's genre in the library. Choosing another genre on the phone changes the card's genre label but not those two fields, so a Chill / Ambient card changed to Deep House keeps the buttons greyed, and a Deep House card changed to Disco keeps the model's band from the old bucket.

**Measured cost.** Driven both ways by the review. Nothing is written from an energy answer until U1024, so no library state is wrong; the phone shows a stale mark, and a card whose genre is corrected into a split folder cannot take an energy answer until it is dealt again.

**Closes when:** U1024, which applies energy answers, decides the band against the genre that will stand, or the deal sends the split per genre. Ledger only.
