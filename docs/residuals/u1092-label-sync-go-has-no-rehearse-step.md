---
title: label sync --go lands with no rehearse step, so a native landing the rule requires a rehearsal for stops at its apply
found: at the round two review of #1429, U1092, 2026-12-09.
issue: no
---

**The mechanism.** `crate label sync --go` (`cli/label_sync.py`) takes a
label's purchases to `intake land` and prints the decide and apply that answer
its gate, with no rehearse step. Under the rehearsal rule (U1092) an apply of
a native landing the rule requires a rehearsal for (a change, a large plan, an
unproven landing, or write code changed since its last equal rehearsal, which
the whole package fingerprint makes true after most merges) is refused
`rehearsal-required` until the landing is rehearsed.

**Measured cost.** Read, not driven natively, since no native label sync
fixture exists. Nothing is written: the refusal names its remedy, rehearse
with `--rehearse` and answer again, so the cost is a step the printed commands
do not name.

**Closes when:** `label sync --go` runs `tail.rehearse` before the landing as
`sync land` and `sync bandcamp` do, or prints the rehearse step. Ledger only:
the refusal blocks nothing a named step does not clear.
