---
title: The Tailscale order test's casefold assertion can never fail as written
found: at the review of #1332, U1056, 2026-12-02.
issue: no
---

**The mechanism.** `test_a_tailscale_on_path_comes_before_the_mac_apps_binary`
asserts `str(on_path).casefold() != str(app).casefold()`, but the two fakes sit
in folders whose names differ (`bin`, `Tailscale.app`), so the assertion holds
whatever the file names are. The folder layout is what keeps them apart; the
assertion only documents it, and removing it changes no test outcome.

**Measured cost.** None to a person: maintainer facing, read by the review
round, not driven further.

**Closes when:** the assertion is dropped, or replaced by a suite guard that
fails on any two fixture paths in one folder that differ only in letter case.
Ledger only.
