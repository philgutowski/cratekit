---
title: A tag rows, tag suggest or tag set rehearsal that failed keeps its area, so another under the same run refuses output-exists
found: at the build of #1682, U1179, 2026-12-22.
issue: no
---

**The mechanism.** `rehearsal.open_area` names a rehearsal's folder by the
run, and a rehearsal that fails keeps it to be read, as `sync removed`'s and
`adopt move`'s do (U1178). The refusal of an unrehearsed apply names `crate
--run RUN ... --rehearse`, so a second try after a failure (rekordbox open part
way, a full disk) meets the kept folder and is refused `output-exists`.

**Measured cost.** One more plan: the verb run again without `--run` opens a
new run whose rehearsal has its own folder. Nothing is written either way.

**Closes when:** a rehearsal under a run whose earlier one failed takes a
folder of its own, for every verb on the rule. Ledger only.
