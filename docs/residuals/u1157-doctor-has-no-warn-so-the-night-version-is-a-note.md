---
title: Doctor has no warn status, so an older or unreadable night copy is a note whose words open warn, not a warn row
found: at the build of #1626, U1157, 2026-12-19.
issue: no
---

**The mechanism.** `crate schedule show` reads `schedule.night_version` as `warn` when the night's agent runs an older Cratekit than the copy in use, or one whose version cannot be read. Doctor's findings are only `ok`, `fail` and `info` (`cli/findings.py`). The build first read it as `fail`, and round one of the review drove `crate setup` refusing `doctor-check-failed` over it, since setup refuses on any doctor FAIL while the older night still runs. So doctor carries it as `info` whose detail opens `warn:`, the release check's rule (never a FAIL inside setup).

**Measured cost.** None driven: the words say warn and name the fix, but a reader scanning doctor by status sees a note, not a warning, and a sitting's readiness must read the words.

**Closes when:** doctor gains a warn status that neither fails setup nor reads as a note, or Phillip decides a note is enough. Ledger only: the product says nothing false.
