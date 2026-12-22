---
title: The guards verb's temporary place check and its baseline place kill no test, and a machine that cannot give the place reads red, not refused
found: at the review of the U1183 branch, U1183, 2026-12-22.
issue: no
---

**The mechanism.** `cmd_guards` in `scripts/cloud_battery.py` checks
`refusal_for(place)` and takes the baseline's place, disk or memory, before
it runs the guard files. Removing the check (the run directory then refuses
on its own, with another message) or forcing the place to disk killed no
test in `tests/test_cloud_battery.py`, since every test baseline is on disk.
A machine that cannot give the place prints `guards red` and exits 1, where
`compare` exits 2 for the same condition.

**Measured cost.** None to a person: `guards` is a builder's early check and
never a verdict a merge, a cut or the driver reads, and the full `compare`
refuses the same machine on its own. Driven by the review, two zero kills.

**Closes when:** a test drives `guards` against a memory baseline and a
refused place, and the refusal says `REFUSED` with its own exit code. Ledger
only.
