---
title: A swipe review's Apply in the app writes over backups that turned five days old after the click
found: at the review of #1396, U1078, 2026-12-08.
issue: no
---

**The mechanism.** `crate swipe serve --review-waiting` mints the backup acknowledgment as
`app` by the ages rule when the person clicks Review, then leaves the run at
`swipe.apply.confirm`. The person answers in the gate window later; `swipe apply` checks
only that the acknowledgment is still valid (`apply_cli._preconditions`), for up to its
twelve hours (`session_ack.DEFAULT_ACK_VALIDITY`), and reads no age again. A backup four
days and some hours old at the click can be past five days at the Apply.

**Measured cost.** Driven at the review: a review brought to its gate over backups four days
old, both ages then recorded as five days two hours, and the app's own answer (`run decide
--actor app --expect-digest --continue`) exited 0 and removed the row, its file moved to the
Trash. The write is the one the person approved on the screen, nothing is lost, and every gate
the app answers already rests on the same twelve hour window.

**Closes when:** the gate window mints the acknowledgment again before answering a gate that
writes the database, or the ages rule's acknowledgment records the ages it read and
`_preconditions` refuses once they plus the time since reach five days. Ledger only.
