---
title: A fork finishes without an outside analysis share the remote does not hold and says nothing of it, and three wordings mislead
found: at the review of #1105, U975, round one, 2026-11-30.
issue: no
---

**The mechanism.** With the database outside the library root and no share
mirror on the remote, the restore plan reports `ShareRestore.ABSENT`, which
`fork_library` drops: the fork finishes and its payload does not say the
analysis files did not come. An unmarked snapshot named with `--snapshot`
is refused with the restore's sentence "It is pulled only when it is named"
followed by the fork's step to take a backup. A stamp in the same second as
the database's last change refuses. A finished fork prints its plan payload
and nothing of the target or of the second Mac's next step.

**Measured cost.** Driven by the round one review on fixtures; the share's
absence on a real backup's remote was not measured, since a real backup
carries an outside share.

**Closes when:** the fork's payload carries the share's answer and warns on
ABSENT, the unmarked snapshot refusal says the fork never takes one, and the
human output names the target and the next step.
