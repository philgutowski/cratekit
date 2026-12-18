---
title: The rehearsal area carries only the rekordbox version record of the installation state, not the rest a hand copy took
found: at the build of #1563, U1138, 2026-12-17.
issue: no
---

**The mechanism.** A session's hand copy for the visit took the whole
installation state less `swipe_clips` and `jobs`. The shared area U1138
reuses carries only `rekordbox_versions` (U1099) into a fresh installation
state, since nothing else there is read by a write intent open, and the
three verbs plan and write with what the area holds. A verb that someday
reads another installation entry under the area would read it absent.

**Measured cost.** None driven: the three verbs' rehearsals equal their live
plans on the fixtures, and the adopt's plan reads the live library state read
only. The next attended visit's rehearsals, compared with the live digests in
the sitting record, are the live measure.

**Closes when:** a visit rehearsal by flag equals its live plan at a sitting,
or a verb found reading another installation entry carries it into the area
as `INSTALLATION_CARRIED` does the version record. Ledger only.
