---
title: A ledger archive at its 5000 line limit has no room for a closing paragraph, so closing an entry there fails the ledger test
found: at the battery of #1688, U1173, 2026-12-22.
issue: no
---

**The mechanism.** `docs/ledger/R-2282-R-2602.md` stood at 4997 lines on main, and closing R-2507 and R-2568 there added four, so `tests/test_restart_and_residual_files.py::test_the_shipped_ledger_holds_every_heading_once_in_files_within_the_limit` failed at 5001. This unit joined two wrapped lines of R-2568's last paragraph to land at 5000, the limit; the next closing paragraph in that file fails the test again, and `board.py` has no step that splits a full archive.

**Measured cost.** A unit that closes an entry in a full archive reads one test newly failing and must find a line to save, as here. Maintainer facing.

**Closes when:** `board.py` splits an archive past its limit into two files named by what they hold, or a closing paragraph is allowed past the limit. Ledger only.
