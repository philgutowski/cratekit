---
title: A kept copy's manifest rewritten by hand under the same ids is accepted
found: at the second review round of #1507, U1114, 2026-12-11.
issue: no
---

**The mechanism.** `_earlier_copy_kept` in `src/cratekit/intake/missing_cli.py` checks that the manifest beside the copy names the copy's track ids, not that each row's provenance is what the pass wrote. Rows rewritten with another `source_ref` and title under the same ids were accepted with a shorter list; a manifest that does not parse is refused.

**Measured cost.** Not driven past the acceptance: no consumer of a hand rewritten manifest was run. Only a person editing Cratekit's own list files by hand produces it.

**Closes when:** the kept copy's manifest rows are compared with the provenance the pass would write for the rows still listed. Ledger only.
