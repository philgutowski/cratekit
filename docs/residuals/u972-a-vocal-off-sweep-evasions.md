---
title: The sweep for Vocal off as the visit standard reads fixed phrases, so a reworded statement of the old standard passes it
found: at the review of #1100, U972, 2026-11-30.
issue: no
---

**The mechanism.** `test_no_sentence_in_the_tree_says_vocal_off_as_the_standard`
in `tests/test_rekordbox_visit_skill.py` matches `Vocal off`, `Vocal and CUE
off` and a `Vocal | off` table row, in any case on word boundaries, over the
source, every project and shipped skill, `README.md`, `CONCEPTS.md`,
`docs/GUIDE.md` and `docs/METHOD-local.md`. Three exemptions let the reading
and the dated history through: a match ending `analysed with Vocal off`, `the
dialog is expected to show Vocal off` or `while Vocal off`, in any file, and
anything inside the visit skill's history paragraph. So "Vocal is off in
Phillip's standard", an instruction written inside that paragraph, or "the
standard is that every row is analysed with Vocal off" each pass, as review
round one drove on a scratch copy.

**Measured cost.** None at the head: a grep of the tree outside the records
found no such sentence, so no producer exists today. The cost is a future
edit that restates the old standard in words the sweep does not read, which
the pinned table, `drift.NORMAL_SETTINGS` and the pinned sentences still
catch wherever they are the edit's target. Review round two drove the sweep
itself: dropping `README.md`, `docs/METHOD-local.md`, `docs/GUIDE.md` or
`CONCEPTS.md` from its sources, or its leading word boundary, kills no test,
since none of them holds a match today; its any case match against a case
sensitive exemption would read a later lowercase read back ("a row analysed
with vocal off") as an offender, a red test and no user cost; and the
negative pin "The one field a visit moves" forbids the last wording by its
words, so another wording of it passes.

**Closes when:** the sweep reads every statement of the standard by its
meaning rather than its words, for instance a single sentence each doc
quotes from `drift.NORMAL_SETTINGS`, or a maintainer judges the fixed
phrases enough. Ledger only: maintainer facing, no producer.
