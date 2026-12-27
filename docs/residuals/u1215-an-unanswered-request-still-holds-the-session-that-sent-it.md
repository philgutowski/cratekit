---
title: An access request nobody answers still holds the session that sent it once its background command ends
found: building #1974, U1215, 2026-12-27.
issue: no
---

**The mechanism.** The `crate-sync` skill's step 1 sends `request_access` for
rekordbox only straight after a message of Phillip's and beside a command
already running in the background. The request is one tool call, and the
session takes no other step until that call returns. So the background command
finishes, but the step after it waits until the dialog closes. Step 6's request
for full screen control holds the rotation, the swipe steps and the mirror the
same way.

**Measured cost.** Not driven here, since no container has desktop control. At
sitting 133 a request sent mid pass closed unanswered only after ten hours and
held the session behind it (the card). The rule narrows it to a dialog sent
within ten minutes of his own message, and does not remove it.

**Closes when:** an attended sitting shows a request can be given a time limit
or withdrawn, and the skill uses it. Ledger only: no file or row is at risk.
