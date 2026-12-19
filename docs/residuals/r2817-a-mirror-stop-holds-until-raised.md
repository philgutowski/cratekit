---
title: The account mirror's recorded stop at its own ceiling holds every later pass back until the ceiling is raised, however the account has changed since
found: at the build of R-2817 (#1643), 2026-12-19.
issue: no
---

**The mechanism.** `sync_owned_step.plan_mirror` records a mirror plan its
own ceiling stopped in the installation state entry `mirror_stop`, and every
later pass at a ceiling no higher plans nothing (`mirror-stopped-at-ceiling`).
The record has no age: if the account shrinks so a whole plan would now fit,
the pass still skips it until `[provider] mirror_calls` is raised, a pass is
run with a higher `--calls`, or the mirror is planned by hand and reaches its
gate through a pass. A mirror run by hand with `crate organize --only mirror`
does not clear it, though the ceiling refusal's own row and the crate-sync
skill name a run by hand as a way to plan it, so a person who follows that
advice and applies the plan still sees every later pass skip the mirror
until the key is raised.

**Measured cost.** Driven by the round one review on R-2813's stand: a third
pass whose plan had shrunk to 800 calls was still skipped at a ceiling of
1,000, with no call made. Nothing is lost: the warn row names the stop, when
it was, and the key to raise on every pass it skips, and one pass at a higher
ceiling clears it. Whether a whole plan passes 1,000 calls is unmeasured; the
largest measured is 805.

**Closes when:** the record expires after a set age, or is keyed on more
than the ceiling, or a run of the mirror by hand that reaches its gate clears
it too. Ledger only: the row says what to
do, and nothing is lost.
