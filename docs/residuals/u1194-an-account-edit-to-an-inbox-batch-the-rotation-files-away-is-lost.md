---
title: An account edit to an INBOX batch the same organize run rotates away is neither taken nor named, and the mirror then removes its playlist
found: at review round two of #1696, U1194, 2026-12-22, driven on the branch and on its merge base alike.
issue: yes
---

**The mechanism.** `crate organize` writes its rotation before its mirror
edits. A track added on the account to an `INBOX <batch>` playlist whose batch
the rotation moves to its archive leaves the edits step stale, so it is refused
`decision-stale` alone. The next `organize` no longer mirrors that batch as an
INBOX one: its mirror edits step plans nothing and names nothing, and the
account side plans the removal of the account playlist that holds the edit.

**Measured cost.** Driven on fixtures: after the rotation landed, the edits
step read `nothing`, no edit named, and a full `organize --report` planned
`remove playlist: 1`. A person's edit is lost with a clean report. Running
`--only mirror-edits` first keeps it, driven by
`test_the_edits_taken_first_are_kept_when_the_batch_is_filed_away`, which the
stale step's words and the guide now say.

**Closes when:** organize takes the edits before it rotates, or carries an
edit to an archived batch, or names it and leaves its account playlist alone.
