---
title: A recorder whose clock went back to 2000 dates the master 2000, and the split takes that year
found: at the review of #2132, U1254, 2027-01-01.
issue: no
---

**The mechanism.** `tagged_day` and `recorded_on` read a date before 1990 or still to come as unknown. A clock that resets to a later year, such as 2000, gives a date that looks real.

**Measured cost.** A broadcast WAV written with the date 2000-01-01 gave a master dated so. The job's warning and the split's report both name the day and where it came from, and `--year` corrects it. No recorder that resets to 2000 was driven.

**Closes when:** a real recorder is seen to do it and its reset date is known. Ledger only.
