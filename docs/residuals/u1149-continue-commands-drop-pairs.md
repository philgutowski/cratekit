---
title: A --pairs pass's other ways on, and the duplicate second check row's filter, are unheld
found: at the review of #1598, U1149, round two, 2026-12-18.
issue: no
---

**The mechanism.** Round two of U1149 found the stop at `pair` printed `crate sync land --pass-run RUN` without `--pairs`, so continuing it as printed planned no pair; `_ended` now keeps the flag for every stop of a `--pairs` pass. The other ways on `sync_land.py` prints (an intake job that failed, open passes to choose from, a staging folder held by an earlier pass, a refused preflight on `--pass-run`) still call `_continue_command` without it, as before U1149. And `_closed_again` drops an earlier `closed_again` row before adding its own, so a pass whose rehearsal found nothing and then checks again at the pair step carries one row; round two removed that filter and no test failed.

**Measured cost.** Not driven past reading: the menu bar app and `sync night` add `--pairs` themselves, so only a person continuing by hand loses the pair planning, which the next pass with `--pairs` makes. The duplicate row would be a second `sync.land.closed_again` row no reader keys on.

**Closes when:** `_continue_command` takes the pass's own flags at every call, and a test reads one `closed_again` row after a rehearsal that found nothing in a `--pairs` pass. Ledger only: no named cost was driven.
