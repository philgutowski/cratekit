---
title: A library whose volume identity cannot be a marker and whose first backup to an empty folder is cut off part way is refused on every retry
found: at the review of #1107, U977, round two, 2026-11-30.
issue: no
---

**The mechanism.** The claim that lets an interrupted first backup be retried
is the marker, written before anything is sent. `identity_marker` returns
None for an identity that is not plainly a name (a typed `My Drive`), so such
a library writes none, its first sync leaves files and no marker and no
record, and the retry is refused `backup-destination-foreign` as unmarked.
The plan warns such a library that its destinations go unmarked and that
this retry is refused; the guide says the same.

**Measured cost.** Driven at round two through the setup verb with a typed
identity of `My Drive` (2 of 4 typed identities tried were unmarkable), a
first sync failed part way, and two retries refused. On macOS setup reads a
plain identity off the volume, so a person must type one. The way on is an
empty folder, one re-upload.

**Closes when:** setup refuses an identity a marker cannot name, or the files
portion keeps a local note of the destination it began, which vouches for
the retry. Ledger only.
