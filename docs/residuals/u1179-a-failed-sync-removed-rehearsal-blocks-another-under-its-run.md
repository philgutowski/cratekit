---
title: A sync removed rehearsal that failed keeps its area, so the command its refusal names is refused output-exists with no way past named
found: at the review of #1682, U1179, 2026-12-22.
issue: no
---

**The mechanism.** `rehearsal.open_area` names a rehearsal's folder by the
run, and one that fails keeps it. `sync removed` rehearses only under the run
its gate showed, so after a failure (rekordbox opened part way, a full disk)
the same command is refused `output-exists`, which names no step. `tag rows`,
`tag suggest` and `tag set` name the rehearsal under a run of its own
(U1179, `tagging/rehearsed.py`).

**Measured cost.** Read, not driven, for `sync removed`; driven for the tag
verbs at the review. Planning the removal again opens a run of its own.
Nothing is written either way.

**Closes when:** `open_area`'s refusal, or `sync removed`'s, names what to run.
Ledger only.
