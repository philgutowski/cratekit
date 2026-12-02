---
title: A cloud battery baseline measured while the tree is edited records the edit's own failures as the machine's, so compare excuses them
found: at the reading of U1052's battery record, U1055, #1331, 2026-12-02.
issue: no
---

**The mechanism.** `scripts/cloud_battery.py: cmd_baseline` writes every failing id into `.cloud-battery/baseline.txt` whatever `measured_tree` says of the tree. A dirty or moved tree reaches only the run record's `clean_tree` field, which `compare` never reads before it subtracts the baseline's ids. That field is gone by then anyway: the run record is one shared file, which the next `compare` overwrites, and the header of `baseline.txt` carries no clean flag. U1052 (#1322) ran its baseline while its first edits were made. Its `feat(u1052)` commit `d61349a` added `value.encode("utf-8")` to `core/keychain_mac.py`. So `tests/test_reserved_causes.py::test_the_at_risk_population_is_recomputed_from_the_tree_and_pinned` failed in that baseline and was kept as the machine's: 177 excused ids, against 176 in U1050's, U1053's and U1056's (U1051's 177 is the same red, taken into a baseline on a red `main`). The record saw the unclean run record, but checked only that the failure list named none of the touched test files. The pin test is not one of those files, so it was missed. `compare` at `f4f9c3e`, whose tree carries the literal and no pin entry, read 0 newly failing, and the red merged as `6c8c76d`. U1050 found it after merging main again and pinned the entry at `7c600e7`.

**Measured cost.** One red pin on `main` for three hours, from U1052's merge at 15:33 UTC to U1050's at 18:33 UTC. U1050's battery and the Mac's standing battery each read it as a new failure, and U1055 was filed for it. No shipped verb is touched.

**Closes when:** `baseline` refuses to write its ids, or `compare` refuses to read them, when the tree the baseline measured was not clean at one commit, with a test that edits a file during a baseline run and sees the refusal. Ledger only: the cost falls on the merge battery, not on a person using the verbs.
