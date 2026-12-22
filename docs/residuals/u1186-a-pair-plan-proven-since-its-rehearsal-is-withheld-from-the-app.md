---
title: A pair plan whose rehearsal was of older write code, and which no longer needs one, is never approvable from the app
found: at the review of #1675, U1186, 2026-12-22.
issue: no
---

**The mechanism.** The app approves the rekordbox pair gate only over an
`equal` or `skipped` verdict (`RehearsalVerdict.pairMayApply`, U1186). When a
plan's digest was rehearsed under older write code and the verb has since been
proven under today's, `rehearsal_verbs.verdict` reads `differs-in-writes`,
yet the rule requires no rehearsal, so `assert_may_apply` lets any actor apply.
The pass's `sync pair --rehearse --if-required` answers `skipped` and does not
show the gate again (`sync_pair_step.rehearse`), so the screen keeps
`differs-in-writes` and the app withholds Approve. The window's advice now
names a terminal `crate --run RUN sync pair --rehearse`, which does clear it.

**Measured cost.** Read from the code, not driven: it needs a release while
the pair waits and then a proof of the new write code. A person sees no
Approve on a gate the engine would apply, and answers it at the terminal or
rehearses again. Nothing is written wrong; the app is only more conservative
than the engine.

**Closes when:** the pair gate's screen says whether its rehearsal is
required, and the app reads that beside the verdict, as the engine does.
Ledger only: an answer withheld, never one offered that the engine refuses.
