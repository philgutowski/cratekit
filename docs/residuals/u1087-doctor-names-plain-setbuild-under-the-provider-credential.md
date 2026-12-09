---
title: doctor names setbuild among the verbs a missing provider credential stops, though only --from-sets needs it
found: at the review of #1423, U1087, 2026-12-09.
issue: no
---

**The mechanism.** A verb that writes must declare a doctor check (`tests/test_cli_contract.py` conformance 8), and checks are declared per verb, so `setbuild` declares `credential.provider` for `--from-sets` and doctor lists plain `setbuild` under that row.

**Measured cost.** Driven at the review: under the full profile, `setbuild` is in the row's `verbs_requiring`. No run is stopped: doctor checks feed the report only.

**Closes when:** a check can be declared for one mode of a verb, or doctor's wording says which mode needs it.
