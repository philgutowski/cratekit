---
title: Two twin home tests hard code 2026 and fail on the real clock from New Year's Day 2027
found: at the review of #1595, U1146, 2026-12-18.
issue: no
---

**The mechanism.** `tests/test_twin_homes_move.py` holds `YEAR` at 2026 while the landing it drives makes its twins in the calendar's year, which no fixture of that file pins, so from 2027-01-01 the suite reads another year than it asserts.

**Measured cost.** Driven by U1146's round two review and again by its author, with the date `batch_name` reads moved to 2027-01-02: `test_a_home_holding_a_jobs_twin_name_makes_it_in_the_year_folder_and_says_why` and `test_two_jobs_one_homed_and_one_not_each_land_in_their_own_folder` fail, on origin/main's code as on the branch. No verb's user pays; every battery reads two new failures from New Year.

**Closes when:** the file pins `batch_name.calendar_today` and `batch_name.today` to its year, as U1146 did for the account playlist landing fixture. Ledger only.
